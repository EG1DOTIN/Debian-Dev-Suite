# Feature Release: Battery Alerts, Drawing & Notes Modules, and GUI Manager v1.3.0

**Release:** `v1.3.0` • **Date:** 2026-12-09

Comprehensive, concise summary of all newly added hardware/productivity modules (**Setup-Battery-Monitor**, **Setup-Drawing**, **Setup-Notes**), GUI Manager UX enhancements, version bump (`v1.2.0` → `v1.3.0`), and documentation updates across **Debian Dev Suite** on branch `feature/enhancements-and-add-new-tools`.

---

## 1. New Modular `Setup-*` Packages (`21` → `24` Suite Modules)

All three new modules implement `--install`, rootless `--status`, `--uninstall`, `--help`, zero telemetry guarantees, and full integration into [Setup-GUI-Manager](../Setup-GUI-Manager/README.md), [Setup-Doctor/doctor.sh](../Setup-Doctor/doctor.sh), and root [README.md](../README.md):

- **Customizable Low & Critical Battery Sound Alerts** — [Setup-Battery-Monitor/setup-battery-monitor.sh](../Setup-Battery-Monitor/setup-battery-monitor.sh), [Setup-Battery-Monitor/main.py](../Setup-Battery-Monitor/main.py), [Setup-Battery-Monitor/src/](../Setup-Battery-Monitor/src), [Setup-Battery-Monitor/README.md](../Setup-Battery-Monitor/README.md)
  - Modular Python (`main.py` + `src/`: `config.py`, `battery_reader.py`, `sound_alert.py`, `monitor.py`, `cli.py`, `gui.py`) with isolated [pyrightconfig.json](../Setup-Battery-Monitor/pyrightconfig.json).
  - Monitors `/sys/class/power_supply/BAT*` & AC status alongside optional `TLP` telemetry (`tlp-stat -s`), cross-linked in [Setup-Deep-Sleep/README.md](../Setup-Deep-Sleep/README.md).
  - Supports customizable **Low** (`--low`, default `20%`) and **Critical** (`--critical`, default `10%`) thresholds, **AC Charger Plug-In (`<= 1s` AC On-Line) chime** (`--power-chime`, `--power-sound`), repeat cooldowns (`--low-repeat`, `--critical-repeat`), multi-chime ring count (`--rings`), volume (`--volume`), built-in synthesized 16-bit PCM `.wav` tones or custom sound files, multi-backend playback (`paplay`, `pw-play`, `aplay`, `canberra-gtk-play`, `ffplay`), `notify-send` alerts, `--autostart [on|off|status]`, and a **PySide6** Settings/Test GUI (`--gui`).

- **Lightweight Canvas Drawing & PDF Annotation** — [Setup-Drawing/setup-drawing.sh](../Setup-Drawing/setup-drawing.sh), [Setup-Drawing/README.md](../Setup-Drawing/README.md)
  - Installs native, zero-telemetry Debian APT packages **KolourPaint** (`github.com/KDE/kolourpaint`, Qt raster pixel/mockup editor) and **Xournal++** (`github.com/xournalpp/xournalpp`, GTK3 whiteboard & PDF annotator) with `--kolourpaint` / `--xournalpp` / `--install` / `--yes` options and `0 MB` idle RAM.

- **Local-First & E2EE Markdown Notebook (Joplin)** — [Setup-Notes/setup-notes.sh](../Setup-Notes/setup-notes.sh), [Setup-Notes/README.md](../Setup-Notes/README.md)
  - Installs lightweight **Joplin CLI/TUI** (`--cli`, isolated rootless `npm` prefix `~/.local/share/dev-setups/joplin-cli` symlinked to `~/.local/bin/joplin`) and optional **Joplin Desktop** (`--desktop` / `--all`) via official `laurent22/joplin` `.AppImage` with upstream `.sha512` / `sha256` verification.
  - Enforces privacy defaults (`"autoUpdateEnabled": false`, `"trackLocation": false`, `"clipperServer.autoStart": false`, default `"sync.target": 0`), manual login autostart (`--autostart [on|off|status]`), and non-destructive uninstall preserving `~/.config/joplin*`.

---

## 2. Setup-GUI-Manager UI & UX Enhancements

Upgraded [Setup-GUI-Manager](../Setup-GUI-Manager/README.md) (`24` audited modules, `12` startup items) across [constants.py](../Setup-GUI-Manager/src/constants.py), [widgets.py](../Setup-GUI-Manager/src/widgets.py), [dialogs.py](../Setup-GUI-Manager/src/dialogs.py), [main_window.py](../Setup-GUI-Manager/src/main_window.py), [module_detector.py](../Setup-GUI-Manager/src/module_detector.py), [modules_catalog.py](../Setup-GUI-Manager/src/modules_catalog.py), and [autostart.py](../Setup-GUI-Manager/src/autostart.py):

- **Bottom Terminal Hide/Show & Expand/Collapse**:
  - Added header **`💻 Hide Terminal` / `💻 Show Terminal`** button (`toggle_console_visibility()`) and console **`✕ Hide`** button to toggle bottom console visibility while preserving its bottom dock position (`splitter.indexOf(console_widget) == 1`).
  - Added console **`⤢ Expand` / `⤡ Collapse`** button (`toggle_console_expand()`) to grow/shrink bottom terminal height (~`62%` vs compact `~190px`) without detaching from the bottom; automatically opens before streaming any command output.
- **UI Zoom Controls (`100%` Minimum – `160%`) & Saved Layout State**:
  - Added header **`−` / `100%` / `+`** zoom bar and keyboard shortcuts (`Ctrl++`, `Ctrl+=`, `Ctrl+-`, `Ctrl+0`) backed by `ModernStyleSheet.build_style(scale)` and `ModuleCardWidget.apply_zoom(scale)`, keeping `100%` (`920×640`) as `ZOOM_MIN` and scaling cards, badges, headers, console, and modal dialogs (`ModuleDetailsDialog`, `SettingsDialog`) cleanly in place without corrupting maximized windows.
  - Added persistent local UI state (`load_gui_prefs()` / `save_gui_prefs()` in `~/.config/debian-dev-suite/gui_manager.json`, `0600`) remembering chosen zoom level, bottom terminal visibility/expand state, compact console height, and maximized state across restarts.
- **Extended Runtime Status Filter Pills**:
  - Added live-counted status pills alongside search & category filters: **`All`**, **`✔ Installed`**, **`▶ Running`**, **`✦ Ready`**, **`⏸ Stopped`**, **`⚠ Partial`**, and **`○ Available`** (`_matches_status_filter()`, `_refresh_status_counts()`, `_fit_pill_widths()`).
- **High-Contrast RGBA Monogram Badges & Module Wiring**:
  - Fixed the Qt QSS 8-digit hex alpha ambiguity (`#RRGGBB22` parsed by Qt as `#AARRGGBB`) by introducing `hex_to_rgb()` and `build_badge_stylesheet()` with true `rgba(r, g, b, alpha)` gradients, high-contrast dark-UI accent colors, and uniform 2–3 character codes across all `24` modules.
  - Added `ModuleDetector.check_battery_monitor()`, `check_drawing()`, `check_notes()`, registered Battery Monitor & Joplin Notes in `AutostartManager.AUTOSTART_ITEMS` (`12` total), and added Doctor checks `#21–#23` in [Setup-Doctor/doctor.sh](../Setup-Doctor/doctor.sh).
- **Desktop Shortcut Icon & 1-Click Safe Suite Updater** — [setup-manager.sh](../Setup-GUI-Manager/setup-manager.sh), [main_window.py](../Setup-GUI-Manager/src/main_window.py), [dialogs.py](../Setup-GUI-Manager/src/dialogs.py):
  - Added `--desktop-icon` / `--remove-desktop-icon` (plus integration in `--install`, `--uninstall`, `--status`, and 1-click button in `SettingsDialog`) placing a trusted, executable `.desktop` shortcut onto the dynamically resolved `~/Desktop` folder (`gio set metadata::trusted true`).
  - Added `--update` / `--check-update` and header **`⬆ Update`** button running safe fast-forward `git pull --ff-only`, `.venv` sync, shortcut refresh, and live UI version reload strictly on explicit user trigger (zero background telemetry).

---

## 3. Version & Documentation Updates

- Bumped single source of truth [VERSION](../VERSION) from `1.2.0` to `1.3.0`.
- Updated [README.md](../README.md) (version badge/references, GUI Manager highlights, Audit Table, Hardware Matrix, Directory Map, Modules `24–25`, Quick Start table, and Third-Party Credits for KolourPaint, Xournal++, and Joplin) and [Setup-GUI-Manager/README.md](../Setup-GUI-Manager/README.md) (`v1.3.0`, zoom, terminal controls, status filter pills, `24` modules, `12` startup items).

---

## 4. Verification Summary

| Check / Suite | Scope | Result |
| :--- | :--- | :--- |
| `bash -n` | All `32` `.sh` scripts across repository | **32 / 32 passed** |
| `.venv/bin/python -m py_compile` | All `64` `.py` files across repository | **64 / 64 passed** |
| `main.py --version` & `setup-manager.sh --status` | Suite version resolution (`v1.3.0`) & PySide6 runtime | **Passed (`v1.3.0`)** |
| [Setup-Battery-Monitor/setup-battery-monitor.sh](../Setup-Battery-Monitor/setup-battery-monitor.sh) `--test` | Syntax/AST, 0-network audit, clamping, WAV synthesis, hysteresis | **5 / 5 passed** |
| [Setup-Hinglish/test_suite.sh](../Setup-Hinglish/test_suite.sh) | Transliteration, CLI, CDN/CSP, DOM | **26 / 26 passed** |
| [Setup-Brightness/setup-brightness.sh](../Setup-Brightness/setup-brightness.sh) `--test` | AST, 0-network audit, clamping, warmth RGB, CLI | **6 / 6 passed** |
| [doctor.sh](../doctor.sh) | Full system & `24`-module audit | **0 failures** |
| Offscreen PySide6 UI tests (`QT_QPA_PLATFORM=offscreen`) | Terminal hide/expand, zoom (`100%–160%`), 7 status filters, dialogs, visual grab | **All passed** |
| Policy & lint greps | PySide6-only compliance across Python modules, zero hardcoded local `file://` links | **Passed** |
