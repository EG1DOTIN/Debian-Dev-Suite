"""
PySide6 (Qt6 LGPLv3) desktop GUI and system tray controller for Setup-Brightness.
"""

import fcntl
import os
import re
import signal
import subprocess
import sys
from pathlib import Path
from typing import Dict, Optional

from .config import (
    CONFIG_DIR,
    CONFIG_FILE,
    MAX_GAMMA,
    MAX_HW_BACKLIGHT,
    MAX_SOFTWARE_BRIGHTNESS,
    MIN_GAMMA,
    MIN_HW_BACKLIGHT,
    MIN_SOFTWARE_BRIGHTNESS,
    PRESETS,
    ProfileManager,
)
from .display_manager import DisplayManager
from .hardware import HardwareBacklightManager
from .warmth import WarmthEngine

DARK_STYLE = """
QMainWindow, QWidget {
    background-color: #181825;
    color: #cdd6f4;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    font-size: 13px;
}
QTabWidget::pane {
    border: 1px solid #313244;
    border-radius: 8px;
    background-color: #1e1e2e;
    padding: 10px;
}
QTabBar::tab {
    background: #181825;
    color: #a6adc8;
    padding: 8px 18px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    border: 1px solid #313244;
    border-bottom: none;
    font-weight: 600;
}
QTabBar::tab:selected {
    background: #1e1e2e;
    color: #89dceb;
    border-bottom: 2px solid #89b4fa;
}
QGroupBox {
    border: 1px solid #313244;
    border-radius: 8px;
    margin-top: 18px;
    font-weight: bold;
    color: #89b4fa;
    padding: 12px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 5px;
}
QSlider::groove:horizontal {
    border: none;
    height: 8px;
    background: #313244;
    border-radius: 4px;
}
QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #89b4fa, stop:1 #89dceb);
    border-radius: 4px;
}
QSlider::handle:horizontal {
    background: #cdd6f4;
    border: 2px solid #89b4fa;
    width: 18px;
    margin-top: -5px;
    margin-bottom: -5px;
    border-radius: 9px;
}
QSlider::handle:horizontal:hover {
    background: #ffffff;
    border-color: #89dceb;
}
QPushButton {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 7px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #45475a;
    border-color: #89b4fa;
    color: #ffffff;
}
QPushButton:pressed {
    background-color: #1e1e2e;
}
QPushButton.preset-btn {
    background-color: #24273a;
    border: 1px solid #363a4f;
    padding: 8px 10px;
    font-size: 12px;
}
QPushButton.preset-btn:hover {
    background-color: #363a4f;
    border-color: #fab387;
    color: #fab387;
}
QPushButton.primary-btn {
    background-color: #89b4fa;
    color: #11111b;
    border: none;
}
QPushButton.primary-btn:hover {
    background-color: #b4befe;
}
QCheckBox {
    spacing: 8px;
    color: #cdd6f4;
    font-weight: 500;
}
QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid #45475a;
    background: #313244;
}
QCheckBox::indicator:checked {
    background: #89b4fa;
    border-color: #89b4fa;
}
QLabel.badge {
    background-color: #313244;
    color: #89dceb;
    border-radius: 4px;
    padding: 2px 8px;
    font-family: monospace;
    font-weight: bold;
}
QMenu {
    background-color: #1e1e2e;
    color: #cdd6f4;
    border: 1px solid #45475a;
    padding: 4px;
}
QMenu::item:selected {
    background-color: #313244;
    color: #89dceb;
}
"""


def _set_slider_silently(slider, label, value: int, text: str) -> None:
    """Update a Qt slider and its badge label without re-triggering signal handlers."""
    slider.blockSignals(True)
    slider.setValue(value)
    label.setText(text)
    slider.blockSignals(False)


def _acquire_single_instance_lock(lock_path: Optional[Path] = None):
    """Acquire an exclusive non-blocking flock so only one GUI/tray icon runs at a time."""
    path = lock_path or (Path(CONFIG_DIR) / "gui.lock")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(path), os.O_CREAT | os.O_RDWR, 0o600)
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


def _signal_existing_instance(lock_path: Path, cmdline_markers: tuple[str, ...]) -> bool:
    """Send SIGUSR1 to the already-running PID stored in lock_path if cmdline matches."""
    try:
        pid = int(lock_path.read_text(encoding="ascii").strip().splitlines()[0])
    except (OSError, ValueError, IndexError):
        return False
    if pid <= 0 or pid == os.getpid():
        return False
    try:
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().decode("utf-8", errors="ignore")
    except OSError:
        return False
    if not any(marker in cmdline for marker in cmdline_markers):
        return False
    try:
        os.kill(pid, signal.SIGUSR1)
        return True
    except OSError:
        return False


def launch_gui() -> None:
    """Initialize PySide6 QApplication, display sliders, and system tray controller."""
    module_dir = Path(__file__).resolve().parent.parent
    try:
        import PySide6.QtCore as QtCore
        import PySide6.QtGui as QtGui
        import PySide6.QtWidgets as QtWidgets
    except ImportError:
        repo_venv = module_dir.parent / ".venv" / "bin" / "python3"
        if repo_venv.is_file() and os.access(repo_venv, os.X_OK) and sys.executable != str(repo_venv):
            os.execv(str(repo_venv), [str(repo_venv)] + sys.argv)
        print("[-] Error: PySide6 is required for the GUI.")
        print("    Install PySide6: sudo apt install python3-pyside6.qtwidgets")
        print("    Or run: ./setup-brightness.sh --install")
        print("    You can still use the CLI interface: brightness-control --help")
        sys.exit(1)

    QApplication = QtWidgets.QApplication
    QMainWindow = QtWidgets.QMainWindow
    QWidget = QtWidgets.QWidget
    QVBoxLayout = QtWidgets.QVBoxLayout
    QHBoxLayout = QtWidgets.QHBoxLayout
    QLabel = QtWidgets.QLabel
    QSlider = QtWidgets.QSlider
    QPushButton = QtWidgets.QPushButton
    QTabWidget = QtWidgets.QTabWidget
    QCheckBox = QtWidgets.QCheckBox
    QSystemTrayIcon = QtWidgets.QSystemTrayIcon
    QMenu = QtWidgets.QMenu
    QMessageBox = QtWidgets.QMessageBox
    QGroupBox = QtWidgets.QGroupBox

    Qt = QtCore.Qt
    QIcon = QtGui.QIcon
    QAction = QtGui.QAction
    QtHorizontal = Qt.Orientation.Horizontal
    QtAlignCenter = Qt.AlignmentFlag.AlignCenter

    app = QApplication(sys.argv)
    app.setApplicationName("Brightness & Color Controller")
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(DARK_STYLE)

    # Single-instance guard (zero extra deps: flock + POSIX SIGUSR1 — works without QtNetwork)
    lock_path = Path(CONFIG_DIR) / "gui.lock"
    lock_fd = _acquire_single_instance_lock(lock_path)
    if lock_fd is False:
        woke = _signal_existing_instance(
            lock_path, ("Setup-Brightness", "brightness-controller", "brightness-control")
        )
        if woke:
            print("[ℹ] Brightness & Color Controller is already running — raising existing window.")
        else:
            print("[ℹ] Brightness & Color Controller is already running.")
        sys.exit(0)

    class BrightnessMainWindow(QMainWindow):
        """Main window hosting per-monitor sliders, presets, and system tray icon."""

        def __init__(self):
            super().__init__()
            self.setWindowTitle("Brightness & Color Controller")
            self.setMinimumSize(540, 620)
            self.resize(580, 660)

            icon_paths = [
                "/usr/local/share/icons/hicolor/scalable/apps/brightness-controller.svg",
                str(module_dir / "brightness-controller.svg"),
                os.path.expanduser("~/.local/share/icons/brightness-controller.svg"),
            ]
            for icon_path in icon_paths:
                if os.path.exists(icon_path):
                    self.setWindowIcon(QIcon(icon_path))
                    break

            self.displays = DisplayManager.get_connected_displays()
            self.hw_devices = HardwareBacklightManager.get_backlight_devices()
            self.display_widgets: Dict[str, Dict] = {}

            central = QWidget(self)
            self.setCentralWidget(central)
            main_layout = QVBoxLayout(central)
            main_layout.setContentsMargins(16, 16, 16, 16)
            main_layout.setSpacing(14)

            header_layout = QHBoxLayout()
            title_label = QLabel("✨ Display Brightness & Night Light")
            title_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #89dceb;")
            header_layout.addWidget(title_label)
            header_layout.addStretch()

            self.link_checkbox = QCheckBox("Sync All Displays")
            self.link_checkbox.setToolTip(
                "Apply brightness and color changes across all connected monitors simultaneously"
            )
            self.link_checkbox.setChecked(True)
            header_layout.addWidget(self.link_checkbox)
            main_layout.addLayout(header_layout)

            self.perm_banner = None
            if self.hw_devices and not HardwareBacklightManager.is_writable():
                self.perm_banner = QGroupBox("⚠️ Hardware Backlight Permissions Required (antiX / MX Linux)")
                self.perm_banner.setStyleSheet(
                    "QGroupBox { border: 1px solid #f38ba8; color: #f38ba8; font-weight: bold; "
                    "background-color: #261b24; padding: 10px; border-radius: 8px; }"
                )
                banner_layout = QHBoxLayout(self.perm_banner)
                banner_text = QLabel(
                    "Panel brightness file is currently read-only. Fix rootless permissions to enable physical hardware slider."
                )
                banner_text.setStyleSheet("color: #f5c2e7; font-size: 11px;")
                banner_layout.addWidget(banner_text)
                banner_layout.addStretch()
                fix_btn = QPushButton("🛠️ Fix Permissions")
                fix_btn.setStyleSheet(
                    "background-color: #f38ba8; color: #11111b; font-weight: bold; "
                    "padding: 5px 12px; border-radius: 4px;"
                )
                fix_btn.clicked.connect(self.fix_permissions_action)
                banner_layout.addWidget(fix_btn)
                main_layout.addWidget(self.perm_banner)

            self.preset_buttons: Dict[str, QPushButton] = {}
            preset_group = QGroupBox("⚡ Quick Presets (Customizable Defaults)")
            preset_outer = QVBoxLayout(preset_group)
            preset_outer.setSpacing(6)
            preset_layout = QHBoxLayout()
            preset_layout.setSpacing(8)
            effective_presets = ProfileManager.get_effective_presets()
            for key, preset in effective_presets.items():
                btn = QPushButton(preset["name"])
                btn.setProperty("class", "preset-btn")
                btn.setToolTip(preset["desc"])
                btn.clicked.connect(lambda checked=False, k=key: self.apply_preset(k))
                preset_layout.addWidget(btn)
                self.preset_buttons[key] = btn
            preset_outer.addLayout(preset_layout)

            # Separate Custom Profile Slots (Profile 1 & Profile 2) + Preset Default Controls
            profile_row = QHBoxLayout()
            profile_row.setSpacing(6)
            self.load_p1_btn = QPushButton("▶ Profile 1")
            self.load_p1_btn.setToolTip("Apply saved Custom Profile 1")
            self.load_p1_btn.clicked.connect(lambda: self.load_custom_profile("1"))
            save_p1_btn = QPushButton("Save P1")
            save_p1_btn.setToolTip("Save current sliders into Custom Profile 1")
            save_p1_btn.clicked.connect(lambda: self.save_custom_profile("1"))

            self.load_p2_btn = QPushButton("▶ Profile 2")
            self.load_p2_btn.setToolTip("Apply saved Custom Profile 2")
            self.load_p2_btn.clicked.connect(lambda: self.load_custom_profile("2"))
            save_p2_btn = QPushButton("Save P2")
            save_p2_btn.setToolTip("Save current sliders into Custom Profile 2")
            save_p2_btn.clicked.connect(lambda: self.save_custom_profile("2"))

            save_preset_btn = QPushButton("⚙ Set Preset Default")
            save_preset_btn.setToolTip("Save current slider values as the default for Daylight, Office, Evening, Night, or Ultra-Dim")
            save_preset_btn.clicked.connect(self.save_as_preset_default)

            reset_presets_btn = QPushButton("↺ Reset Presets")
            reset_presets_btn.setToolTip("Restore all preset defaults to factory values")
            reset_presets_btn.clicked.connect(self.reset_preset_defaults)

            profile_row.addWidget(self.load_p1_btn)
            profile_row.addWidget(save_p1_btn)
            profile_row.addWidget(self.load_p2_btn)
            profile_row.addWidget(save_p2_btn)
            profile_row.addStretch()
            profile_row.addWidget(save_preset_btn)
            profile_row.addWidget(reset_presets_btn)
            preset_outer.addLayout(profile_row)
            main_layout.addWidget(preset_group)
            self._refresh_custom_profile_buttons()

            self.tabs = QTabWidget()
            if not self.displays:
                no_disp_label = QLabel(
                    "No connected X11 displays detected.\n(Ensure DISPLAY environment variable is valid)"
                )
                no_disp_label.setAlignment(QtAlignCenter)
                self.tabs.addTab(no_disp_label, "Default")
            else:
                for disp in self.displays:
                    tab_content = self.create_display_tab(disp)
                    tab_title = f"{disp['name']}" + (" (Primary)" if disp["primary"] else "")
                    self.tabs.addTab(tab_content, tab_title)
            main_layout.addWidget(self.tabs)

            bottom_bar = QHBoxLayout()
            save_btn = QPushButton("💾 Save Default Profile")
            save_btn.setToolTip("Saves current settings to ~/.config/brightness-controller/config.json for auto-restore")
            save_btn.clicked.connect(self.save_current_profile)
            bottom_bar.addWidget(save_btn)

            reset_btn = QPushButton("🔄 Reset 100%")
            reset_btn.setToolTip("Resets display to full 100% brightness and neutral 6500K color")
            reset_btn.clicked.connect(lambda: self.apply_preset("day"))
            bottom_bar.addWidget(reset_btn)
            bottom_bar.addStretch()

            tray_btn = QPushButton("📥 Minimize to Tray")
            tray_btn.clicked.connect(self.minimize_or_tray)
            bottom_bar.addWidget(tray_btn)
            main_layout.addLayout(bottom_bar)

            self.setup_tray()
            saved = ProfileManager.load_profile()
            if saved and "displays" in saved:
                self.apply_saved_dict(saved)

        def create_display_tab(self, disp: Dict) -> QWidget:
            """Build per-monitor slider controls (backlight, software brightness, warmth, RGB)."""
            tab = QWidget()
            layout = QVBoxLayout(tab)
            layout.setSpacing(14)
            name = disp["name"]
            widgets: Dict = {}

            if self.hw_devices:
                hw_box = QGroupBox("🔆 Hardware Backlight (Laptop Panel PWM)")
                hw_box_layout = QVBoxLayout(hw_box)
                hw_row = QHBoxLayout()
                hw_val_label = QLabel(f"{self.hw_devices[0]['percent']}%")
                hw_val_label.setProperty("class", "badge")
                hw_row.addWidget(QLabel("Backlight Level:"))
                hw_row.addStretch()
                hw_row.addWidget(hw_val_label)
                hw_box_layout.addLayout(hw_row)

                hw_slider = QSlider(QtHorizontal)
                hw_slider.setRange(MIN_HW_BACKLIGHT, MAX_HW_BACKLIGHT)
                hw_slider.setValue(self.hw_devices[0]["percent"])
                hw_slider.valueChanged.connect(lambda val, lbl=hw_val_label: self.on_hw_slider_changed(val, lbl))
                hw_box_layout.addWidget(hw_slider)

                hw_note = QLabel("Controls physical LED panel illumination (saves laptop battery).")
                hw_note.setStyleSheet("color: #6c7086; font-size: 11px;")
                hw_box_layout.addWidget(hw_note)
                layout.addWidget(hw_box)
                widgets["hw_slider"] = hw_slider
                widgets["hw_label"] = hw_val_label

            soft_box = QGroupBox("💡 Software Brightness (Universal Gamma Dimming)")
            soft_box_layout = QVBoxLayout(soft_box)
            cur_pct = int(round(disp["brightness"] * 100))
            soft_row = QHBoxLayout()
            soft_val_label = QLabel(f"{cur_pct}%")
            soft_val_label.setProperty("class", "badge")
            soft_row.addWidget(QLabel("Brightness:"))
            soft_row.addStretch()
            soft_row.addWidget(soft_val_label)
            soft_box_layout.addLayout(soft_row)

            soft_slider = QSlider(QtHorizontal)
            soft_slider.setRange(int(MIN_SOFTWARE_BRIGHTNESS * 100), int(MAX_SOFTWARE_BRIGHTNESS * 100))
            soft_slider.setValue(cur_pct)
            soft_slider.valueChanged.connect(
                lambda val, d=name, lbl=soft_val_label: self.on_software_slider_changed(val, d, lbl)
            )
            soft_box_layout.addWidget(soft_slider)

            soft_note = QLabel("Compatible with all internal & external monitors (HDMI, DP, VGA).")
            soft_note.setStyleSheet("color: #6c7086; font-size: 11px;")
            soft_box_layout.addWidget(soft_note)
            layout.addWidget(soft_box)
            widgets["soft_slider"] = soft_slider
            widgets["soft_label"] = soft_val_label

            warmth_box = QGroupBox("🌙 Night Light / Eye Care Warmth")
            warmth_box_layout = QVBoxLayout(warmth_box)
            warmth_row = QHBoxLayout()
            warmth_val_label = QLabel("0% (Daylight 6500K)")
            warmth_val_label.setProperty("class", "badge")
            warmth_row.addWidget(QLabel("Color Warmth:"))
            warmth_row.addStretch()
            warmth_row.addWidget(warmth_val_label)
            warmth_box_layout.addLayout(warmth_row)

            warmth_slider = QSlider(QtHorizontal)
            warmth_slider.setRange(0, 100)
            warmth_slider.setValue(disp.get("warmth", 0))
            warmth_slider.valueChanged.connect(
                lambda val, d=name, lbl=warmth_val_label: self.on_warmth_slider_changed(val, d, lbl)
            )
            warmth_box_layout.addWidget(warmth_slider)

            warmth_note = QLabel("Filters harsh blue light to reduce ocular strain and fatigue.")
            warmth_note.setStyleSheet("color: #6c7086; font-size: 11px;")
            warmth_box_layout.addWidget(warmth_note)
            layout.addWidget(warmth_box)
            widgets["warmth_slider"] = warmth_slider
            widgets["warmth_label"] = warmth_val_label

            adv_box = QGroupBox("🎨 Fine RGB Calibration")
            adv_layout = QVBoxLayout(adv_box)
            for idx, (title, s_key, l_key) in enumerate((
                ("Red Channel:", "r_slider", "r_label"),
                ("Green Channel:", "g_slider", "g_label"),
                ("Blue Channel:", "b_slider", "b_label"),
            )):
                row = QHBoxLayout()
                val_label = QLabel(f"{disp['gamma'][idx]:.2f}")
                val_label.setProperty("class", "badge")
                row.addWidget(QLabel(title))
                row.addStretch()
                row.addWidget(val_label)
                adv_layout.addLayout(row)

                slider = QSlider(QtHorizontal)
                slider.setRange(50, 150)
                slider.setValue(int(disp["gamma"][idx] * 100))
                slider.valueChanged.connect(
                    lambda val, d=name, lbl=val_label, ch=idx: self.on_rgb_slider_changed(val, d, lbl, ch)
                )
                adv_layout.addWidget(slider)
                widgets[s_key] = slider
                widgets[l_key] = val_label

            layout.addWidget(adv_box)
            layout.addStretch()
            self.display_widgets[name] = widgets
            return tab

        def minimize_or_tray(self) -> None:
            """Hide to system tray when available, otherwise minimize normally."""
            if hasattr(self, "tray_icon") and self.tray_icon.isVisible():
                self.hide()
            else:
                self.showMinimized()

        def fix_permissions_action(self) -> None:
            """Launch pkexec helper to install udev backlight permissions rootlessly."""
            user_name = os.environ.get("USER") or os.environ.get("LOGNAME") or os.path.basename(os.path.expanduser("~"))
            if not re.match(r"^[a-z_][a-z0-9_-]*\$?$", user_name):
                QMessageBox.warning(self, "Error", "Invalid current username detected.")
                return
            priv_script = (
                'chgrp video /sys/class/backlight/*/brightness 2>/dev/null || true; '
                'chmod 0664 /sys/class/backlight/*/brightness 2>/dev/null || true; '
                'chgrp video /sys/class/leds/*kbd_backlight*/brightness 2>/dev/null || true; '
                'chmod 0664 /sys/class/leds/*kbd_backlight*/brightness 2>/dev/null || true; '
                'BCTL=$(command -v brightnessctl || true); [ -n "$BCTL" ] && [ -u "$BCTL" ] && chmod u-s "$BCTL" 2>/dev/null || true; '
                'mkdir -p /etc/udev/rules.d; '
                'printf \'ACTION=="add|change", SUBSYSTEM=="backlight", RUN+="/bin/chgrp video /sys/class/backlight/%%k/brightness", RUN+="/bin/chmod 0664 /sys/class/backlight/%%k/brightness"\\n\' > /etc/udev/rules.d/90-backlight.rules; '
                'printf \'ACTION=="add|change", SUBSYSTEM=="leds", KERNEL=="*kbd_backlight*", RUN+="/bin/chgrp video /sys/class/leds/%%k/brightness", RUN+="/bin/chmod 0664 /sys/class/leds/%%k/brightness"\\n\' >> /etc/udev/rules.d/90-backlight.rules; '
                'udevadm control --reload-rules 2>/dev/null || true; '
                'udevadm trigger --subsystem-match=backlight 2>/dev/null || true; '
                'usermod -a -G video "$1" 2>/dev/null || true'
            )
            try:
                res = subprocess.run(["pkexec", "bash", "-c", priv_script, "_", user_name])
                if res.returncode == 0:
                    QMessageBox.information(
                        self,
                        "Permissions Granted",
                        "Rootless hardware backlight access has been successfully configured!\n"
                        "The hardware slider now directly controls physical panel brightness.",
                        QMessageBox.StandardButton.Ok,
                    )
                    if self.perm_banner:
                        self.perm_banner.hide()
                    self.hw_devices = HardwareBacklightManager.get_backlight_devices()
                else:
                    QMessageBox.warning(
                        self,
                        "Permission Update Incomplete",
                        "Root authorization was cancelled or failed.\nYou can also run in terminal:\n"
                        "sudo ./setup-brightness.sh --fix-permissions",
                    )
            except Exception as exc:
                QMessageBox.warning(self, "Error", f"Failed to execute permission update: {exc}")

        def _sync_rgb_widgets(self, widgets: Dict, rgb: tuple) -> None:
            for val, s_key, l_key in zip(
                rgb,
                ("r_slider", "g_slider", "b_slider"),
                ("r_label", "g_label", "b_label"),
            ):
                _set_slider_silently(widgets[s_key], widgets[l_key], int(val * 100), f"{val:.2f}")

        def on_hw_slider_changed(self, val: int, label: QLabel) -> None:
            """Apply hardware backlight percent, falling back to xrandr if read-only."""
            label.setText(f"{val}%")
            if not HardwareBacklightManager.set_backlight_percent(val):
                b_val = max(MIN_SOFTWARE_BRIGHTNESS, min(1.0, val / 100.0))
                clamped_pct = round(b_val * 100)
                for disp in self.displays:
                    disp["brightness"] = b_val
                    DisplayManager.apply_display_settings(disp["name"], b_val, disp["gamma"])
                    if disp["name"] in self.display_widgets:
                        w = self.display_widgets[disp["name"]]
                        if "soft_slider" in w:
                            _set_slider_silently(w["soft_slider"], w["soft_label"], clamped_pct, f"{clamped_pct}%")

            if self.link_checkbox.isChecked():
                for w in self.display_widgets.values():
                    if "hw_slider" in w and w["hw_slider"] != self.sender():
                        _set_slider_silently(w["hw_slider"], w["hw_label"], val, f"{val}%")
            self.update_tray_tooltip()

        def on_software_slider_changed(self, val: int, disp_name: str, label: QLabel) -> None:
            """Apply software xrandr brightness across the selected or linked displays."""
            label.setText(f"{val}%")
            b_val = val / 100.0
            targets = self.displays if self.link_checkbox.isChecked() else [d for d in self.displays if d["name"] == disp_name]
            for disp in targets:
                disp["brightness"] = b_val
                DisplayManager.apply_display_settings(disp["name"], b_val, disp["gamma"])
                if self.link_checkbox.isChecked() and disp["name"] in self.display_widgets:
                    w = self.display_widgets[disp["name"]]
                    if w["soft_slider"] != self.sender():
                        _set_slider_silently(w["soft_slider"], w["soft_label"], val, f"{val}%")
            self.update_tray_tooltip()

        def on_warmth_slider_changed(self, val: int, disp_name: str, label: QLabel) -> None:
            """Convert warmth percentage to RGB gamma multipliers and apply live."""
            if val == 0:
                label.setText("0% (Daylight 6500K)")
            elif val < 40:
                label.setText(f"{val}% (Gentle ~5500K)")
            elif val < 70:
                label.setText(f"{val}% (Warm ~4500K)")
            else:
                label.setText(f"{val}% (Amber ~3200K)")

            rgb = WarmthEngine.warmth_to_rgb(val)
            targets = self.displays if self.link_checkbox.isChecked() else [d for d in self.displays if d["name"] == disp_name]
            for disp in targets:
                disp["warmth"] = val
                disp["gamma"] = list(rgb)
                DisplayManager.apply_display_settings(disp["name"], disp["brightness"], disp["gamma"])
                if disp["name"] in self.display_widgets:
                    w = self.display_widgets[disp["name"]]
                    self._sync_rgb_widgets(w, rgb)
                    if self.link_checkbox.isChecked() and w["warmth_slider"] != self.sender():
                        _set_slider_silently(w["warmth_slider"], w["warmth_label"], val, label.text())

        def on_rgb_slider_changed(self, val: int, disp_name: str, label: QLabel, channel: int) -> None:
            """Update an individual R/G/B gamma channel directly."""
            gamma_val = val / 100.0
            label.setText(f"{gamma_val:.2f}")
            targets = self.displays if self.link_checkbox.isChecked() else [d for d in self.displays if d["name"] == disp_name]
            slider_key = ("r_slider", "g_slider", "b_slider")[channel]
            label_key = ("r_label", "g_label", "b_label")[channel]
            for disp in targets:
                disp["gamma"][channel] = gamma_val
                DisplayManager.apply_display_settings(disp["name"], disp["brightness"], disp["gamma"])
                if self.link_checkbox.isChecked() and disp["name"] in self.display_widgets:
                    w = self.display_widgets[disp["name"]]
                    if w[slider_key] != self.sender():
                        _set_slider_silently(w[slider_key], w[label_key], val, f"{gamma_val:.2f}")

        def _collect_current_profile(self) -> Dict:
            """Snapshot current link mode, hardware backlight, and per-display sliders."""
            profile: Dict = {"link_displays": self.link_checkbox.isChecked(), "displays": {}}
            if self.hw_devices:
                first_name = self.displays[0]["name"] if self.displays else ""
                if first_name in self.display_widgets and "hw_slider" in self.display_widgets[first_name]:
                    profile["hw_backlight"] = self.display_widgets[first_name]["hw_slider"].value()
                else:
                    profile["hw_backlight"] = self.hw_devices[0]["percent"]

            for disp in self.displays:
                profile["displays"][disp["name"]] = {
                    "brightness": disp["brightness"],
                    "warmth": disp.get("warmth", 0),
                    "gamma": list(disp["gamma"]),
                }
            return profile

        def _refresh_preset_tooltips(self) -> None:
            effective = ProfileManager.get_effective_presets()
            for key, btn in getattr(self, "preset_buttons", {}).items():
                if key in effective:
                    btn.setToolTip(effective[key]["desc"])

        def _refresh_custom_profile_buttons(self) -> None:
            for slot, btn in (("1", self.load_p1_btn), ("2", self.load_p2_btn)):
                data = ProfileManager.get_saved_slot(slot)
                if data:
                    label = data.get("label") or f"Profile {slot}"
                    hw_str = f" | HW {data['hw_backlight']}%" if "hw_backlight" in data else ""
                    btn.setText(f"▶ {label}")
                    btn.setToolTip(f"Apply saved {label}{hw_str}")
                    btn.setEnabled(True)
                else:
                    btn.setText(f"▶ Profile {slot} (empty)")
                    btn.setToolTip(f"No settings saved yet — click 'Save P{slot}' first")
                    btn.setEnabled(False)

        def save_custom_profile(self, slot: str) -> None:
            """Save current slider state into independent Custom Profile slot 1 or 2."""
            data = self._collect_current_profile()
            if ProfileManager.save_slot(slot, data, label=f"Profile {slot}"):
                self._refresh_custom_profile_buttons()
                QMessageBox.information(
                    self,
                    f"Profile {slot} Saved",
                    f"Saved current brightness, warmth, and gamma settings to Custom Profile {slot}.",
                    QMessageBox.StandardButton.Ok,
                )
            else:
                QMessageBox.warning(self, "Save Error", f"Failed to save Custom Profile {slot}.")

        def load_custom_profile(self, slot: str) -> None:
            """Load and apply independent Custom Profile slot 1 or 2."""
            data = ProfileManager.get_saved_slot(slot)
            if not data:
                QMessageBox.information(
                    self,
                    f"Profile {slot} Empty",
                    f"Custom Profile {slot} has no saved settings yet. Adjust sliders and click 'Save P{slot}'.",
                )
                return
            self.apply_saved_dict(data)

        def save_as_preset_default(self) -> None:
            """Save current slider values as the new default for one of the built-in presets."""
            from PySide6.QtWidgets import QInputDialog

            keys = list(PRESETS.keys())
            labels = [f"{PRESETS[k]['name']} ({k})" for k in keys]
            choice, ok = QInputDialog.getItem(
                self,
                "Save Preset Default",
                "Update default values for which preset using the current slider levels?",
                labels,
                0,
                False,
            )
            if not ok or not choice:
                return
            idx = labels.index(choice)
            preset_key = keys[idx]
            cur = self._collect_current_profile()
            hw_pct = int(cur.get("hw_backlight", self.hw_devices[0]["percent"] if self.hw_devices else 100))
            if self.displays:
                primary = self.displays[0]
                sw_pct = int(round(primary["brightness"] * 100))
                warmth = int(primary.get("warmth", 0))
            else:
                sw_pct = PRESETS[preset_key]["software_pct"]
                warmth = PRESETS[preset_key]["warmth"]

            if ProfileManager.save_preset_override(preset_key, sw_pct, hw_pct, warmth):
                self._refresh_preset_tooltips()
                QMessageBox.information(
                    self,
                    "Preset Updated",
                    f"Updated default values for {PRESETS[preset_key]['name']}:\n"
                    f"Software: {sw_pct}% | HW Backlight: {hw_pct}% | Warmth: {warmth}%",
                )
            else:
                QMessageBox.warning(self, "Save Error", "Failed to save preset default.")

        def reset_preset_defaults(self) -> None:
            """Restore all preset defaults (Daylight, Office, Evening, Night, Ultra-Dim) to factory values."""
            if ProfileManager.reset_preset_overrides():
                self._refresh_preset_tooltips()
                QMessageBox.information(
                    self,
                    "Presets Reset",
                    "All preset defaults have been restored to factory values.",
                )

        def apply_preset(self, preset_key: str) -> None:
            """Apply one of the named presets (uses user-customized defaults if saved)."""
            effective = ProfileManager.get_effective_presets()
            if preset_key not in effective:
                return
            preset = effective[preset_key]
            soft_pct = preset["software_pct"]
            hw_pct = preset["hw_pct"]
            warmth = preset["warmth"]

            if self.hw_devices:
                HardwareBacklightManager.set_backlight_percent(hw_pct)

            rgb = WarmthEngine.warmth_to_rgb(warmth)
            for disp in self.displays:
                disp["brightness"] = soft_pct / 100.0
                disp["warmth"] = warmth
                disp["gamma"] = list(rgb)
                DisplayManager.apply_display_settings(disp["name"], disp["brightness"], disp["gamma"])

            warmth_text = "0% (Daylight 6500K)" if warmth == 0 else f"{warmth}%"
            for w in self.display_widgets.values():
                if "hw_slider" in w:
                    _set_slider_silently(w["hw_slider"], w["hw_label"], hw_pct, f"{hw_pct}%")
                _set_slider_silently(w["soft_slider"], w["soft_label"], soft_pct, f"{soft_pct}%")
                _set_slider_silently(w["warmth_slider"], w["warmth_label"], warmth, warmth_text)
                self._sync_rgb_widgets(w, rgb)
            self.update_tray_tooltip()

        def save_current_profile(self) -> None:
            """Persist current sliders to config.json for login autostart restore."""
            profile = self._collect_current_profile()
            if ProfileManager.save_default_profile(profile):
                QMessageBox.information(
                    self,
                    "Profile Saved",
                    f"Display configuration successfully saved to:\n{CONFIG_FILE}\n\n"
                    "Settings will auto-restore on boot/login.",
                    QMessageBox.StandardButton.Ok,
                )
            else:
                QMessageBox.warning(self, "Save Error", "Failed to save configuration profile.")

        def apply_saved_dict(self, data: Dict) -> None:
            """Hydrate UI widgets and apply settings from a loaded profile dictionary."""
            if "link_displays" in data:
                self.link_checkbox.blockSignals(True)
                self.link_checkbox.setChecked(bool(data["link_displays"]))
                self.link_checkbox.blockSignals(False)

            hw_pct = data.get("hw_backlight")
            if hw_pct is not None and self.hw_devices:
                HardwareBacklightManager.set_backlight_percent(hw_pct)

            disp_map = data.get("displays", {})
            for disp in self.displays:
                if disp["name"] in disp_map and isinstance(disp_map[disp["name"]], dict):
                    cfg = disp_map[disp["name"]]
                    try:
                        bright = max(MIN_SOFTWARE_BRIGHTNESS, min(MAX_SOFTWARE_BRIGHTNESS, float(cfg.get("brightness", 1.0))))
                    except (TypeError, ValueError):
                        bright = 1.0
                    try:
                        warmth = max(0, min(100, int(cfg.get("warmth", 0))))
                    except (TypeError, ValueError):
                        warmth = 0
                    raw_gamma = cfg.get("gamma", [1.0, 1.0, 1.0])
                    if isinstance(raw_gamma, (list, tuple)) and len(raw_gamma) == 3:
                        try:
                            gamma = [
                                max(MIN_GAMMA, min(MAX_GAMMA, float(raw_gamma[0]))),
                                max(MIN_GAMMA, min(MAX_GAMMA, float(raw_gamma[1]))),
                                max(MIN_GAMMA, min(MAX_GAMMA, float(raw_gamma[2]))),
                            ]
                        except (TypeError, ValueError):
                            gamma = [1.0, 1.0, 1.0]
                    else:
                        gamma = [1.0, 1.0, 1.0]
                    disp["brightness"] = bright
                    disp["warmth"] = warmth
                    disp["gamma"] = list(gamma)
                    DisplayManager.apply_display_settings(disp["name"], bright, gamma)

                    if disp["name"] in self.display_widgets:
                        dw = self.display_widgets[disp["name"]]
                        if hw_pct is not None and "hw_slider" in dw:
                            _set_slider_silently(dw["hw_slider"], dw["hw_label"], int(hw_pct), f"{int(hw_pct)}%")
                        b_pct = int(round(bright * 100))
                        _set_slider_silently(dw["soft_slider"], dw["soft_label"], b_pct, f"{b_pct}%")
                        _set_slider_silently(
                            dw["warmth_slider"],
                            dw["warmth_label"],
                            warmth,
                            "0% (Daylight 6500K)" if warmth == 0 else f"{warmth}%",
                        )
                        rgb_tuple = (
                            gamma[0] if len(gamma) > 0 else 1.0,
                            gamma[1] if len(gamma) > 1 else 1.0,
                            gamma[2] if len(gamma) > 2 else 1.0,
                        )
                        self._sync_rgb_widgets(dw, rgb_tuple)
            self.update_tray_tooltip()

        def eventFilter(self, obj, event):
            """Adjust primary/linked display brightness +/-5% on tray icon scroll wheel."""
            if hasattr(self, "tray_icon") and obj is self.tray_icon and event.type() == QtCore.QEvent.Type.Wheel:
                delta = event.angleDelta().y() if hasattr(event, "angleDelta") else 0
                if delta != 0 and self.displays:
                    step = 5 if delta > 0 else -5
                    cur_pct = int(round(self.displays[0]["brightness"] * 100))
                    new_pct = max(
                        int(MIN_SOFTWARE_BRIGHTNESS * 100),
                        min(int(MAX_SOFTWARE_BRIGHTNESS * 100), cur_pct + step),
                    )
                    targets = self.displays if self.link_checkbox.isChecked() else [self.displays[0]]
                    for disp in targets:
                        disp["brightness"] = new_pct / 100.0
                        DisplayManager.apply_display_settings(disp["name"], disp["brightness"], disp["gamma"])
                        if disp["name"] in self.display_widgets:
                            w = self.display_widgets[disp["name"]]
                            _set_slider_silently(w["soft_slider"], w["soft_label"], new_pct, f"{new_pct}%")
                    self.update_tray_tooltip()
                    return True
            return super().eventFilter(obj, event)

        def setup_tray(self) -> None:
            """Create system tray icon with quick presets and scroll-wheel listener."""
            if not QSystemTrayIcon.isSystemTrayAvailable():
                return

            self.tray_icon = QSystemTrayIcon(self)
            self.tray_icon.setIcon(self.windowIcon())
            tray_menu = QMenu()

            open_act = QAction("Open Controller", self)
            open_act.triggered.connect(self.show_and_raise)
            tray_menu.addAction(open_act)
            tray_menu.addSeparator()

            for key, preset in PRESETS.items():
                act = QAction(preset["name"], self)
                act.triggered.connect(lambda checked=False, k=key: self.apply_preset(k))
                tray_menu.addAction(act)

            tray_menu.addSeparator()
            for slot in ("1", "2"):
                p_act = QAction(f"Load Custom Profile {slot}", self)
                p_act.triggered.connect(lambda checked=False, s=slot: self.load_custom_profile(s))
                tray_menu.addAction(p_act)

            tray_menu.addSeparator()
            save_act = QAction("Save Default Profile", self)
            save_act.triggered.connect(self.save_current_profile)
            tray_menu.addAction(save_act)

            quit_act = QAction("Quit Controller", self)
            quit_act.triggered.connect(app.quit)
            tray_menu.addAction(quit_act)

            self.tray_icon.setContextMenu(tray_menu)
            self.tray_icon.activated.connect(self.on_tray_activated)
            self.tray_icon.installEventFilter(self)
            self.tray_icon.show()
            self.update_tray_tooltip()

        def update_tray_tooltip(self) -> None:
            """Refresh tray tooltip text with current brightness percentage."""
            if hasattr(self, "tray_icon"):
                b_pct = int(round(self.displays[0]["brightness"] * 100)) if self.displays else 100
                self.tray_icon.setToolTip(f"Brightness: {b_pct}%\nClick to open • Scroll wheel to adjust")

        def show_and_raise(self) -> None:
            """Restore window visibility (even if minimized or hidden in tray) and focus."""
            if self.isMinimized():
                self.showNormal()
            self.setWindowState(
                (self.windowState() & ~Qt.WindowState.WindowMinimized) | Qt.WindowState.WindowActive
            )
            self.show()
            self.raise_()
            self.activateWindow()

        def on_tray_activated(self, reason) -> None:
            """Toggle window visibility on tray click or double click."""
            if reason in (
                QSystemTrayIcon.ActivationReason.Trigger,
                QSystemTrayIcon.ActivationReason.DoubleClick,
            ):
                if self.isVisible():
                    self.hide()
                else:
                    self.show_and_raise()

        def changeEvent(self, event):
            super().changeEvent(event)

        def closeEvent(self, event):
            """Keep tray applet alive on window close unless no tray is active."""
            if hasattr(self, "tray_icon") and self.tray_icon.isVisible():
                self.hide()
                event.ignore()
            else:
                event.accept()

    win = BrightnessMainWindow()
    win.show()

    # Async-signal-safe SIGUSR1 handler + QTimer so duplicate launches always raise this window
    show_flag = {"pending": False}

    def _on_sigusr1(_signum, _frame) -> None:
        show_flag["pending"] = True

    signal.signal(signal.SIGUSR1, _on_sigusr1)
    ipc_timer = QtCore.QTimer(win)
    ipc_timer.setInterval(150)

    def _poll_show_flag() -> None:
        if show_flag["pending"]:
            show_flag["pending"] = False
            win.show_and_raise()

    ipc_timer.timeout.connect(_poll_show_flag)
    ipc_timer.start()

    def _cleanup_single_instance() -> None:
        ipc_timer.stop()
        if isinstance(lock_fd, int):
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
                os.close(lock_fd)
            except OSError:
                pass

    app.aboutToQuit.connect(_cleanup_single_instance)
    exec_func = getattr(app, "exec", getattr(app, "exec_", sys.exit))
    try:
        sys.exit(exec_func())
    finally:
        _cleanup_single_instance()
