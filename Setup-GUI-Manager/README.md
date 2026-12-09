# Setup-GUI-Manager — Visual Control Center & Setup Orchestrator

Part of the **[Debian Dev Suite](https://github.com/)**.

**Debian Dev Suite Manager (v1.3.0)** is a modern, high-performance, native graphical control center for managing your complete Debian/MX Linux development environment. It provides a visual dashboard to audit installed components, trigger one-click installations or clean uninstalls, watch live shell commands stream in an embedded terminal, and inspect detailed diagnostic health reports.

![Debian Dev Suite GUI Manager](gui-manager-preview.png)

---

## Key Features

### 1. Visual Installation & Health Audit
- **Real-Time Module Discovery**: Scans all 24 Debian-Dev-Suite modules asynchronously and categorizes each into **INSTALLED / RUNNING / READY**, **STOPPED**, **PARTIAL**, or **AVAILABLE** states:
  - 🟢 **INSTALLED / RUNNING / READY**: Active, configured, and verified.
  - 🔵 **STOPPED**: Installed background service currently stopped (click **Start & Open**).
  - 🟡 **PARTIAL**: Partially installed or missing optional components.
  - ⚪ **AVAILABLE**: Not yet installed, ready for 1-click installation.
- **System Specs Summary**: Displays real-time OS distribution, kernel version, CPU architecture & vector instructions, RAM/swap headroom, active init system (systemd or SysVinit / antiX / MX Linux), and GPU/CUDA acceleration.
- **Search, Category & Status Filters**: Filter instantly by keyword, module category (*Core Developer*, *AI & Machine Learning*, *System & Hardware*, *Cloud & Productivity*), and live runtime status pills (**All**, **Installed**, **Running**, **Ready**, **Stopped**, **Partial**, **Available**).
- **Accessible UI Scaling (Zoom In / Zoom Out)**: Scale the entire interface from the `100%` baseline minimum up to `160%` using the header **− / 100% / +** buttons or keyboard shortcuts (`Ctrl++`, `Ctrl+-`, `Ctrl+0`)—scaling fonts, cards, crisp high-contrast RGBA monogram badges, and dialogs together.

### 2. Individual Module Install & Clean Uninstall
- **One-Click Actions**: Every module card provides dedicated **Install**, **Reinstall**, and **Uninstall** buttons.
- **Safe Confirmation Dialogs**: Prevents accidental removals with clear command previews.
- **Privilege Escalation**: Automatically leverages `pkexec` or `sudo` for operations requiring system package installations (`apt`) or kernel modifications.

### 3. Integrated Bottom Live Terminal Console
- **Real-Time Output Streaming**: Subprocesses stream stdout and stderr line-by-line as commands execute—no frozen windows or waiting until completion.
- **Full ANSI Color Support**: Translates terminal escape codes into rich HTML colors, rendering script checkmarks (✔), warnings (⚠), and section banners natively.
- **Hide / Show & Expand / Collapse Controls**: Keep the console anchored cleanly at the bottom—toggle its visibility anytime via the top **💻 Hide/Show Terminal** button (or console **✕ Hide**), and switch between compact dock height and an expanded tall log view via **⤢ Expand / ⤡ Collapse**. Automatically re-opens whenever a module command runs.
- **Interactive Stdin Input Bar**: Allows sending input directly to running commands (e.g. typing `y`, choices, or confirmations).
- **Process Controls**: Dedicated **Stop (⏹)**, **Clear (🧹)**, and **Copy Log (📋)** buttons.

### 4. Direct App & Service Launchers
- Quick-open buttons for installed graphical applications and local web services:
  - 📝 **Geany IDE**
  - 📖 **Markdown Viewer**
  - 💬 **LibreChat Web UI** (`http://127.0.0.1:3080`)
  - 🐙 **Localhost Forgejo** (`http://127.0.0.1:3000`)
  - ☀️ **Brightness Controller GUI**
  - 🇮🇳 **Easy Hindi Typing Web App** (`http://127.0.0.1:8765`)
  - 📦 **VirtualBox VM Manager**
  - ☁️ **Google Drive Folder** (`~/GoogleDrive`)

### 5. Per-App Startup Mode Settings (Auto-Start vs Manual Start)
- **Settings Dialog (`⚙ Settings`)**: Configure individual background services and desktop utilities independently between **Auto-Start on Boot/Login** and **Manual Start Only (On-Demand)**.
- **Bulk Presets**: Includes quick actions to reset to balanced defaults (**Minimal/Default**) or set all background services to **All Manual** for ultra-low boot RAM.
- **Supported Services & Utilities**: Conky System Monitor, Battery Low & Critical Alert, Forgejo (`127.0.0.1:3000`), LibreChat (`127.0.0.1:3080`), Joplin Notes Desktop, Brightness Auto-Restore, Google Drive Mount, local `llama-server` AI, Hinglish IBus Daemon, UFW Firewall, `earlyoom` Low-RAM Guard, and ZRAM Compressed Swap.

---

## Folder Structure

```text
Setup-GUI-Manager/
├── main.py                      # Entrypoint (--version, --help, PySide6 QApplication boot)
├── setup-manager.sh             # CLI wrapper (--launch, --status, --create-venv, --install, --uninstall)
├── debian-dev-manager.desktop   # XDG Desktop application menu shortcut
├── debian-dev-suite.svg         # Scalable vector application icon
├── README.md                    # Complete GUI Manager & Python module documentation
└── src/                         # Modular PySide6 application package
    ├── __init__.py              # Package re-exports
    ├── constants.py             # Paths, version loader, user resolution, palette & ModernStyleSheet
    ├── ansi.py                  # ANSIColorConverter (ANSI SGR -> safe HTML)
    ├── system_inspector.py      # SystemInspector & SysInfoWorker (OS/CPU/RAM/GPU/init thread)
    ├── module_detector.py       # ModuleDetector & StatusAuditWorker (24 rootless module audits)
    ├── modules_catalog.py       # MODULES_CONFIG registry for all 24 suite modules
    ├── autostart.py             # AutostartManager querying per-app Auto-Start vs Manual status
    ├── widgets.py               # CleanNoFocusProxyStyle & ModuleCardWidget
    ├── dialogs.py               # ModuleDetailsDialog (4 tabs) & SettingsDialog
    └── main_window.py           # MainWindow dashboard, filters, QProcess console & launchers
```

---

## Python Architecture, Classes & Procedures Reference

| Source File | Primary Symbols | Responsibility |
|---|---|---|
| `main.py` | `main()` | Parses `--version` / `--help`, initializes `QApplication` with `CleanNoFocusProxyStyle("Fusion")`, and shows `MainWindow`. |
| `src/constants.py` | `ensure_xdg_runtime_dir()`, `load_suite_version()`, `resolve_target_user()`, `build_badge_stylesheet()`, `ModernStyleSheet`, `MODULE_BADGES`, `ZOOM_MIN`/`ZOOM_MAX` | Resolves `REPO_ROOT`, invoking user under `sudo`/`pkexec`, version from `../VERSION`, zoomable dark Slate QSS (`ModernStyleSheet.build_style(scale)`), and high-contrast RGBA monogram badges. |
| `src/ansi.py` | `ANSIColorConverter.to_html(text)` | Escapes raw HTML, strips cursor sequences, and converts ANSI SGR color/bold codes into HTML `<span>` styling. |
| `src/system_inspector.py` | `SystemInspector.get_system_summary()`, `SysInfoWorker` | Rootless async collector reading `/etc/os-release`, `uname`, PID 1 init (`systemd` vs SysVinit), `/proc/cpuinfo`, `/proc/meminfo`, and `nvidia-smi`/`lspci`. |
| `src/module_detector.py` | `ModuleDetector.check_*()`, `StatusAuditWorker` | Provides 24 rootless module status checks (`INSTALLED`, `STOPPED`, `PARTIAL`, `NOT_INSTALLED`) executed asynchronously on `QThread`. |
| `src/modules_catalog.py` | `MODULES_CONFIG` | Declarative metadata registry (commands, tags, install paths, privileges, CLI guides, and upstream credits) for all 24 modules. |
| `src/autostart.py` | `AutostartManager.AUTOSTART_ITEMS`, `AutostartManager.get_mode(item)` | Queries `--autostart status` / `autostart status` across 12 toggleable services/utilities and distinguishes `ENABLED` vs `MANUAL`. |
| `src/widgets.py` | `CleanNoFocusProxyStyle`, `ModuleCardWidget` (`apply_zoom()`) | Suppresses dotted focus marquees and renders zoomable module cards with crisp gradient monogram badges and dynamic status controls. |
| `src/dialogs.py` | `ModuleDetailsDialog`, `SettingsDialog` | Implements the zoom-aware 4-tab details modal (`Overview`, `CLI`, `Third-Party`, `README`) and the `⚙ Settings` per-app startup configurator. |
| `src/main_window.py` | `MainWindow` (`set_zoom()`, `toggle_console_visibility()`, `toggle_console_expand()`, `on_status_filter_selected()`) | Hosts header controls, UI zoom bar, category & runtime status filter pills, responsive card grid, and hideable/expandable bottom `QProcess` console. |

---

## Quick Start

### 1. Launch from Terminal (Rootless & Automated Isolation)
You can launch the GUI Manager instantly from the repository root:
```bash
./manager.sh
```
Or from the module directory:
```bash
cd Setup-GUI-Manager
./setup-manager.sh
```
> **Self-Managing Shared Virtual Environment (`.venv`)**:
> On first run, `setup-manager.sh` automatically creates a shared Python virtual environment at the repository root (`.venv`), links system packages with 0s overhead, and verifies or installs PySide6 rootlessly. This virtual environment is shared across all Python tools in the project (including `Setup-GUI-Manager` and `Setup-Brightness`). You do **not** need to manually activate a venv or run pip.

### 2. Non-Root Diagnostic Health Check
```bash
./setup-manager.sh --status
```

### 3. Explicitly Prepare Virtual Environment (Optional)
```bash
./setup-manager.sh --create-venv
```

### 4. Install System Menu Shortcut (Optional)
To register the GUI Manager in your system's application menu (XFCE, KDE, GNOME, etc.) and create a global `debian-dev-manager` command:
```bash
sudo ./setup-manager.sh --install
```

### 5. Clean Uninstallation of Shortcut
```bash
sudo ./setup-manager.sh --uninstall
```

---

## Command-Line Usage

```text
Debian Dev Suite GUI Manager — Command Line Interface

Usage:
  ./setup-manager.sh [OPTION]

Options:
  (no arguments), --launch, -l   Launch Debian Dev Suite Manager GUI (auto-initializes .venv)
  --status, -s                   Check GUI dependencies, Python bindings & desktop integration
  --create-venv, --venv          Explicitly create or refresh isolated Python virtual environment (.venv)
  --install, -i                  Install system desktop shortcut, icon & /usr/local/bin/debian-dev-manager
  --uninstall, -u                Remove desktop shortcuts, icon & global symlinks
  --help, -h                     Display this help message
```

---

## Architectural & Privacy Guarantees

- **100% Offline & Zero Telemetry**: Absolutely zero cloud analytics, tracking beacons, or network phone-home calls.
- **Dual Init System Compatible**: Works seamlessly under both standard Debian `systemd` and SysVinit / OpenRC (antiX / MX Linux lightweight modes).
- **Zero Hardcoding**: Dynamically resolves user home directories, script paths, and usernames using POSIX standards.
- **Root Separation**: Running the GUI or inspecting module statuses never requires `sudo` privileges.

---

## Third-Party Open Source Attribution

Debian Dev Suite Manager acts as an integration and orchestration interface, utilizing the following open source technologies:
- **PySide6**: Official Qt for Python bindings developed by [The Qt Company](https://www.qt.io/) (LGPLv3).
- **Python 3**: Python Software Foundation License.
