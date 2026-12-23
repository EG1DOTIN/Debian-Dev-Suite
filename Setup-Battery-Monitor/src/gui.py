"""
PySide6 (Qt6 LGPLv3) visual settings configurator and sound tester for Setup-Battery-Monitor.
Only imported when launched with `--gui` (daemon mode stays pure Python stdlib).
"""

import os
import sys
from pathlib import Path
from typing import Dict

from .battery_reader import BatteryReader
from .config import BatteryConfig, ConfigManager, CONFIG_FILE
from .sound_alert import SoundAlertEngine

DARK_STYLE = """
QMainWindow, QWidget {
    background-color: #181825;
    color: #cdd6f4;
    font-family: 'Inter', 'Ubuntu', 'DejaVu Sans', 'Liberation Sans', sans-serif;
    font-size: 13px;
}
QScrollArea {
    background-color: transparent;
    border: none;
}
QGroupBox {
    background-color: #1b1c2a;
    border: 1px solid #313244;
    border-radius: 8px;
    margin-top: 10px;
    padding-top: 18px;
    padding-left: 12px;
    padding-right: 12px;
    padding-bottom: 10px;
    font-weight: bold;
    color: #89b4fa;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 6px;
    background-color: #181825;
}
QLabel {
    background: transparent;
}
QSpinBox, QLineEdit {
    background-color: #11111b;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 3px 8px;
    min-height: 22px;
    font-size: 13px;
}
QSpinBox:focus, QLineEdit:focus {
    border-color: #10b981;
}
QCheckBox {
    spacing: 8px;
    font-weight: 500;
}
QPushButton {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 6px 14px;
    min-height: 22px;
    font-weight: 600;
    outline: none;
}
QPushButton:hover {
    background-color: #45475a;
    border-color: #89b4fa;
}
QPushButton.primary {
    background-color: #10b981;
    color: #0f172a;
    border: 1px solid #10b981;
    font-weight: bold;
}
QPushButton.primary:hover {
    background-color: #34d399;
}
QSlider::groove:horizontal {
    height: 8px;
    background: #313244;
    border-radius: 4px;
}
QSlider::sub-page:horizontal {
    background: #10b981;
    border-radius: 4px;
}
QSlider::handle:horizontal {
    background: #cdd6f4;
    border: 2px solid #10b981;
    width: 16px;
    margin: -4px 0;
    border-radius: 8px;
}
"""


def build_battery_window():
    """Construct Qt application (if needed) and return (app, BatteryAlertWindow instance)."""
    module_dir = Path(__file__).resolve().parent.parent
    try:
        from PySide6.QtCore import Qt, QTimer
        from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPen, QPixmap
        from PySide6.QtWidgets import (
            QApplication,
            QCheckBox,
            QFileDialog,
            QGridLayout,
            QGroupBox,
            QHBoxLayout,
            QLabel,
            QLineEdit,
            QMainWindow,
            QMessageBox,
            QPushButton,
            QScrollArea,
            QSlider,
            QSpinBox,
            QVBoxLayout,
            QWidget,
        )
    except ImportError:
        repo_venv = module_dir.parent / ".venv" / "bin" / "python3"
        if repo_venv.is_file() and os.access(repo_venv, os.X_OK) and sys.executable != str(repo_venv):
            os.execv(str(repo_venv), [str(repo_venv)] + sys.argv)
        print("[-] Error: PySide6 is required for the GUI (--gui).", file=sys.stderr)
        print("    Install: sudo apt install python3-pyside6.qtwidgets python3-pyside6.qtgui python3-pyside6.qtcore", file=sys.stderr)
        sys.exit(1)

    app = QApplication.instance() or QApplication(sys.argv)
    if isinstance(app, QApplication):
        app.setApplicationName("Battery Low & Critical Alert Settings")
        app.setStyle("Fusion")
        pal = app.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor("#181825"))
        pal.setColor(QPalette.ColorRole.WindowText, QColor("#cdd6f4"))
        pal.setColor(QPalette.ColorRole.Base, QColor("#11111b"))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#1e1e2e"))
        pal.setColor(QPalette.ColorRole.Text, QColor("#cdd6f4"))
        pal.setColor(QPalette.ColorRole.Button, QColor("#2a2b3d"))
        pal.setColor(QPalette.ColorRole.ButtonText, QColor("#cdd6f4"))
        pal.setColor(QPalette.ColorRole.Highlight, QColor("#10b981"))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#0f172a"))
        app.setPalette(pal)
        app.setStyleSheet(DARK_STYLE)

    badge_pixmap = QPixmap(64, 64)
    badge_pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(badge_pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#10b981"), 4))
    painter.setBrush(QColor("#0f172a"))
    painter.drawRoundedRect(6, 16, 46, 32, 6, 6)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#10b981"))
    painter.drawRoundedRect(53, 25, 6, 14, 2, 2)
    painter.drawRoundedRect(13, 23, 28, 18, 3, 3)
    painter.end()
    app_icon = QIcon(badge_pixmap)

    class BatteryAlertWindow(QMainWindow):
        """Configuration dashboard for thresholds, sound files, volume, and live status."""

        def __init__(self):
            super().__init__()
            self.setWindowTitle("Battery Low & Critical Alert — Settings")
            if not app_icon.isNull():
                self.setWindowIcon(app_icon)
            self.setMinimumSize(640, 720)
            self.resize(740, 880)
            self.cfg = ConfigManager.load()
            self._build_ui()
            self._refresh_battery_banner()

            self._poll_timer = QTimer(self)
            self._poll_timer.timeout.connect(self._refresh_battery_banner)
            self._poll_timer.start(5000)

        def _build_ui(self) -> None:
            outer = QWidget(self)
            self.setCentralWidget(outer)
            outer_layout = QVBoxLayout(outer)
            outer_layout.setContentsMargins(16, 14, 16, 14)
            outer_layout.setSpacing(12)

            # Header Row
            header = QHBoxLayout()
            header.setSpacing(10)
            if not badge_pixmap.isNull():
                icon_lbl = QLabel()
                icon_lbl.setPixmap(badge_pixmap.scaled(26, 26, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                header.addWidget(icon_lbl)
            title = QLabel("Low & Critical Battery Sound Alert")
            title.setStyleSheet("font-size: 16px; font-weight: bold; color: #34d399;")
            header.addWidget(title)
            header.addStretch()
            outer_layout.addLayout(header)

            # Scrollable container prevents vertical widget clipping on shorter screens
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            body = QWidget()
            root = QVBoxLayout(body)
            root.setContentsMargins(2, 2, 4, 2)
            root.setSpacing(8)

            # 1. Live Status + TLP Group (escape & -> && so Qt does not render _)
            status_box = QGroupBox("Live Hardware && TLP Status")
            status_layout = QVBoxLayout(status_box)
            status_layout.setSpacing(4)
            self.lbl_battery = QLabel("Reading /sys/class/power_supply/...")
            self.lbl_battery.setTextFormat(Qt.TextFormat.RichText)
            self.lbl_tlp = QLabel("TLP Power Management: Checking...")
            self.lbl_tlp.setStyleSheet("color: #94a3b8; font-size: 12px;")
            status_layout.addWidget(self.lbl_battery)
            status_layout.addWidget(self.lbl_tlp)
            root.addWidget(status_box)

            # 2. Thresholds & Intervals
            thresh_box = QGroupBox("Customizable Percentage Thresholds && Timings")
            grid = QGridLayout(thresh_box)
            grid.setHorizontalSpacing(14)
            grid.setVerticalSpacing(7)
            grid.setColumnStretch(0, 1)
            grid.setColumnStretch(1, 1)

            self.spin_low = QSpinBox()
            self.spin_low.setRange(5, 60)
            self.spin_low.setSuffix(" %")
            self.spin_low.setValue(self.cfg.low_threshold)

            self.spin_critical = QSpinBox()
            self.spin_critical.setRange(2, 40)
            self.spin_critical.setSuffix(" %")
            self.spin_critical.setValue(self.cfg.critical_threshold)

            self.spin_interval = QSpinBox()
            self.spin_interval.setRange(5, 300)
            self.spin_interval.setSuffix(" sec")
            self.spin_interval.setValue(self.cfg.poll_interval_sec)

            self.spin_low_repeat = QSpinBox()
            self.spin_low_repeat.setRange(0, 3600)
            self.spin_low_repeat.setSuffix(" sec (0=once)")
            self.spin_low_repeat.setValue(self.cfg.low_repeat_sec)

            self.spin_crit_repeat = QSpinBox()
            self.spin_crit_repeat.setRange(15, 600)
            self.spin_crit_repeat.setSuffix(" sec")
            self.spin_crit_repeat.setValue(self.cfg.critical_repeat_sec)

            self.spin_rings = QSpinBox()
            self.spin_rings.setRange(1, 5)
            self.spin_rings.setSuffix(" chime(s)")
            self.spin_rings.setValue(self.cfg.critical_ring_count)

            rows = [
                ("Low Battery Alert Threshold (e.g. 20–25%):", self.spin_low),
                ("Critical Battery Alarm Threshold (e.g. 10%):", self.spin_critical),
                ("Check Interval:", self.spin_interval),
                ("Low Alert Repeat Cooldown:", self.spin_low_repeat),
                ("Critical Alarm Repeat Cooldown:", self.spin_crit_repeat),
                ("Critical Alarm Ring Count:", self.spin_rings),
            ]
            for r_idx, (lbl_txt, widget) in enumerate(rows):
                widget.setMinimumHeight(30)
                lbl = QLabel(lbl_txt)
                grid.addWidget(lbl, r_idx, 0)
                grid.addWidget(widget, r_idx, 1)

            root.addWidget(thresh_box)

            # 3. Audio & Notifications Group
            sound_box = QGroupBox("Sound Alerts && Desktop Notifications")
            s_layout = QVBoxLayout(sound_box)
            s_layout.setSpacing(7)

            toggles_row = QHBoxLayout()
            toggles_row.setSpacing(14)
            self.chk_sound = QCheckBox("Enable Acoustic Sound")
            self.chk_sound.setChecked(self.cfg.enable_sound)
            self.chk_power_chime = QCheckBox("Charger Plug-In Sound")
            self.chk_power_chime.setChecked(self.cfg.enable_power_connected_sound)
            self.chk_notify = QCheckBox("Desktop Popup (notify-send)")
            self.chk_notify.setChecked(self.cfg.enable_notifications)
            toggles_row.addWidget(self.chk_sound)
            toggles_row.addWidget(self.chk_power_chime)
            toggles_row.addWidget(self.chk_notify)
            toggles_row.addStretch()
            s_layout.addLayout(toggles_row)

            vol_row = QHBoxLayout()
            vol_row.setSpacing(12)
            vol_row.addWidget(QLabel("Alert Volume:"))
            self.slider_vol = QSlider(Qt.Orientation.Horizontal)
            self.slider_vol.setRange(10, 100)
            self.slider_vol.setValue(self.cfg.volume_percent)
            self.lbl_vol = QLabel(f"{self.cfg.volume_percent}%")
            self.lbl_vol.setMinimumWidth(42)
            self.slider_vol.valueChanged.connect(lambda v: self.lbl_vol.setText(f"{v}%"))
            vol_row.addWidget(self.slider_vol)
            vol_row.addWidget(self.lbl_vol)
            s_layout.addLayout(vol_row)

            self._sound_edits: Dict[str, QLineEdit] = {}
            for key, label, current_val in (
                ("low", "Custom Low Alert Audio (blank = built-in chime):", self.cfg.low_sound_path),
                ("critical", "Custom Critical Alarm Audio (blank = urgent beep):", self.cfg.critical_sound_path),
                ("power", "Custom Charger Plug-In Audio (blank = power chime):", self.cfg.power_sound_path),
            ):
                s_layout.addWidget(QLabel(label))

                pick_row = QHBoxLayout()
                pick_row.setSpacing(8)
                edit = QLineEdit(current_val)
                edit.setMinimumHeight(30)
                edit.setPlaceholderText("Default built-in offline WAV alert")
                self._sound_edits[key] = edit

                btn_browse = QPushButton("Browse...")
                btn_browse.setMinimumHeight(30)
                btn_browse.setMinimumWidth(90)
                btn_browse.clicked.connect(lambda _=False, k=key: self._pick_sound_file(k))

                btn_clear = QPushButton("Default")
                btn_clear.setMinimumHeight(30)
                btn_clear.setMinimumWidth(82)
                btn_clear.clicked.connect(lambda _=False, k=key: self._sound_edits[k].setText(""))

                pick_row.addWidget(edit, stretch=1)
                pick_row.addWidget(btn_browse)
                pick_row.addWidget(btn_clear)
                s_layout.addLayout(pick_row)

            root.addWidget(sound_box)
            root.addStretch()
            scroll.setWidget(body)
            outer_layout.addWidget(scroll, stretch=1)

            # Action Footer (crisp ASCII/Unicode icons supported on all fonts)
            footer = QHBoxLayout()
            footer.setSpacing(8)
            btn_test_low = QPushButton("▶ Test Low")
            btn_test_low.setMinimumHeight(36)
            btn_test_low.clicked.connect(lambda: self._test_alert("low"))

            btn_test_crit = QPushButton("▲ Test Critical")
            btn_test_crit.setMinimumHeight(36)
            btn_test_crit.clicked.connect(lambda: self._test_alert("critical"))

            btn_test_power = QPushButton("⚡ Test Charger")
            btn_test_power.setMinimumHeight(36)
            btn_test_power.clicked.connect(lambda: self._test_alert("power"))

            btn_reset = QPushButton("↺ Defaults")
            btn_reset.setMinimumHeight(36)
            btn_reset.clicked.connect(self._reset_defaults)

            btn_save = QPushButton("✓ Save Settings")
            btn_save.setMinimumHeight(36)
            btn_save.setProperty("class", "primary")
            btn_save.clicked.connect(self._save_settings)

            footer.addWidget(btn_test_low)
            footer.addWidget(btn_test_crit)
            footer.addWidget(btn_test_power)
            footer.addStretch()
            footer.addWidget(btn_reset)
            footer.addWidget(btn_save)
            outer_layout.addLayout(footer)

            for btn in self.findChildren(QPushButton):
                btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        def _refresh_battery_banner(self) -> None:
            snap = BatteryReader.read()
            if snap.has_battery and snap.capacity is not None:
                watts_info = f" • {snap.power_watts} W" if snap.power_watts is not None else ""
                ac_info = " (AC Plugged In)" if snap.ac_online else ""
                self.lbl_battery.setText(f"Charge: <b>{snap.capacity}%</b> — {snap.state}{ac_info}{watts_info}")
            else:
                self.lbl_battery.setText("No hardware battery detected (desktop/VM mode — settings &amp; sound tests active)")
            self.lbl_tlp.setText(f"TLP Power Management: {snap.tlp_summary}")

        def _pick_sound_file(self, key: str) -> None:
            chosen, _ = QFileDialog.getOpenFileName(
                self,
                f"Select Custom {key.title()} Battery Sound",
                "/usr/share/sounds",
                "Audio Files (*.wav *.oga *.ogg *.mp3 *.flac);;All Files (*)",
            )
            if chosen:
                self._sound_edits[key].setText(chosen)

        def _apply_config_to_widgets(self, cfg: BatteryConfig) -> None:
            self.spin_low.setValue(cfg.low_threshold)
            self.spin_critical.setValue(cfg.critical_threshold)
            self.spin_interval.setValue(cfg.poll_interval_sec)
            self.spin_low_repeat.setValue(cfg.low_repeat_sec)
            self.spin_crit_repeat.setValue(cfg.critical_repeat_sec)
            self.spin_rings.setValue(cfg.critical_ring_count)
            self.slider_vol.setValue(cfg.volume_percent)
            self.chk_sound.setChecked(cfg.enable_sound)
            self.chk_power_chime.setChecked(cfg.enable_power_connected_sound)
            self.chk_notify.setChecked(cfg.enable_notifications)
            self._sound_edits["low"].setText(cfg.low_sound_path)
            self._sound_edits["critical"].setText(cfg.critical_sound_path)
            self._sound_edits["power"].setText(cfg.power_sound_path)

        def _reset_defaults(self) -> None:
            self._apply_config_to_widgets(BatteryConfig())

        def _collect_config(self) -> BatteryConfig:
            return BatteryConfig(
                low_threshold=self.spin_low.value(),
                critical_threshold=self.spin_critical.value(),
                poll_interval_sec=self.spin_interval.value(),
                low_repeat_sec=self.spin_low_repeat.value(),
                critical_repeat_sec=self.spin_crit_repeat.value(),
                critical_ring_count=self.spin_rings.value(),
                volume_percent=self.slider_vol.value(),
                enable_notifications=self.chk_notify.isChecked(),
                enable_sound=self.chk_sound.isChecked(),
                enable_power_connected_sound=self.chk_power_chime.isChecked(),
                low_sound_path=self._sound_edits["low"].text(),
                critical_sound_path=self._sound_edits["critical"].text(),
                power_sound_path=self._sound_edits["power"].text(),
            ).clamped()

        def _test_alert(self, level: str) -> None:
            cfg = self._collect_config()
            if level == "critical":
                custom, rings, urgency, icon_name = cfg.critical_sound_path, cfg.critical_ring_count, "critical", None
                title = "Test Battery Critical Alert"
                body = f"Preview alert (Low <= {cfg.low_threshold}%, Critical <= {cfg.critical_threshold}%)."
            elif level == "power":
                custom, rings, urgency, icon_name = cfg.power_sound_path, 1, "low", "battery-good-charging"
                title = "Test AC Power Connected Chime"
                body = "Sample charger plug-in chime (AC On-Line)."
            else:
                custom, rings, urgency, icon_name = cfg.low_sound_path, 1, "normal", None
                title = "Test Battery Low Alert"
                body = f"Preview alert (Low <= {cfg.low_threshold}%, Critical <= {cfg.critical_threshold}%)."
            sound_file = SoundAlertEngine.resolve_sound_file(level, custom_path=custom)
            if cfg.enable_notifications:
                SoundAlertEngine.notify(title, body, urgency=urgency, icon_name=icon_name)
            if sound_file:
                SoundAlertEngine.play_file(sound_file, volume_percent=cfg.volume_percent, rings=rings)

        def _save_settings(self) -> None:
            clean = self._collect_config()
            self._apply_config_to_widgets(clean)
            if ConfigManager.save(clean):
                QMessageBox.information(
                    self,
                    "Settings Saved",
                    f"Saved to {CONFIG_FILE}\n\n"
                    f"Low Alert: <= {clean.low_threshold}%\n"
                    f"Critical Alarm: <= {clean.critical_threshold}%\n"
                    "Running background daemon reloads settings automatically.",
                    QMessageBox.StandardButton.Ok,
                )
            else:
                QMessageBox.warning(
                    self,
                    "Save Error",
                    f"Failed to save configuration to {CONFIG_FILE}.",
                    QMessageBox.StandardButton.Ok,
                )

    return app, BatteryAlertWindow()


def _acquire_gui_lock(lock_path: Path):
    """Acquire non-blocking flock so only one Battery Settings window runs at a time."""
    import fcntl

    try:
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    except OSError:
        return None
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return False
    try:
        os.ftruncate(fd, 0)
        os.write(fd, f"{os.getpid()}\n".encode("ascii"))
    except OSError:
        pass
    return fd


def _signal_existing_gui(lock_path: Path) -> bool:
    """Send SIGUSR1 to raise an already-open Battery Settings window."""
    import signal

    try:
        pid = int(lock_path.read_text(encoding="ascii").strip().splitlines()[0])
        if pid <= 0 or pid == os.getpid():
            return False
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().decode("utf-8", errors="ignore")
        if "Setup-Battery-Monitor" not in cmdline and "battery-monitor" not in cmdline:
            return False
        os.kill(pid, signal.SIGUSR1)
        return True
    except (OSError, ValueError, IndexError):
        return False


def launch_gui() -> None:
    """Initialize PySide6 QApplication and show the Battery Alert Customization window."""
    import fcntl
    import signal
    from .config import CONFIG_DIR

    lock_path = CONFIG_DIR / "gui.lock"
    lock_fd = _acquire_gui_lock(lock_path)
    if lock_fd is False:
        _signal_existing_gui(lock_path)
        print("[ℹ] Battery Alert Settings window is already open — raising existing window.")
        sys.exit(0)

    app, win = build_battery_window()
    from PySide6.QtCore import Qt, QTimer

    show_flag = {"pending": False}

    def _on_sigusr1(_signum, _frame) -> None:
        show_flag["pending"] = True

    signal.signal(signal.SIGUSR1, _on_sigusr1)
    ipc_timer = QTimer(win)
    ipc_timer.setInterval(150)

    def _poll_show() -> None:
        if show_flag["pending"]:
            show_flag["pending"] = False
            if win.isMinimized():
                win.showNormal()
            win.setWindowState(
                (win.windowState() & ~Qt.WindowState.WindowMinimized) | Qt.WindowState.WindowActive
            )
            win.show()
            win.raise_()
            win.activateWindow()

    ipc_timer.timeout.connect(_poll_show)
    ipc_timer.start()

    def _cleanup() -> None:
        ipc_timer.stop()
        if isinstance(lock_fd, int):
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
                os.close(lock_fd)
            except OSError:
                pass

    app.aboutToQuit.connect(_cleanup)
    win.show()
    try:
        sys.exit(app.exec())
    finally:
        _cleanup()
