<p align="center">
  <img src="debian-dev-suite.png" alt="Debian Dev Suite Manager Icon" width="96" height="96" />
</p>

# Setup-GUI-Manager — Visual Control Center & Setup Orchestrator

Part of the **[Debian Dev Suite](https://github.com/)**.

**Debian Dev Suite Manager (v1.4.1)** is a modern, high-performance, native graphical control center for managing your complete Debian/MX Linux development environment. It provides a visual dashboard to audit installed components, trigger one-click installations or clean uninstalls, watch live shell commands stream in an embedded terminal, and inspect detailed diagnostic health reports.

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
- **Accessible UI Scaling (Zoom In / Zoom Out) & Saved Layout**: Scale the entire interface from the `100%` baseline minimum up to `160%` using the header **− / 100% / +** buttons or keyboard shortcuts (`Ctrl++`, `Ctrl+-`, `Ctrl+0`). Your chosen zoom scale, bottom terminal visibility/expand state, and window maximized preference are saved locally to `~/.config/debian-dev-suite/gui_manager.json` (`0600`) and automatically restored on next launch.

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

### 5. Per-App Startup Mode & Desktop Shortcut Settings
- **Settings Dialog (`⚙ Settings`)**: Configure individual background services and desktop utilities independently between **Auto-Start on Boot/Login** and **Manual Start Only (On-Demand)**, plus create or remove a clickable **`~/Desktop` shortcut icon** for `manager.sh` in 1 click.
- **Bulk Presets**: Includes quick actions to reset to balanced defaults (**Minimal/Default**) or set all background services to **All Manual** for ultra-low boot RAM.
- **1-Click Suite Updater (`⬆ Update`)**: Header button (or `./manager.sh --update`) safely fetches and fast-forward pulls updates from git (`git pull --ff-only`), preserves local modifications and untracked files, re-syncs `.venv`, refreshes desktop icons, and reloads suite statuses without background telemetry.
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
| `src/constants.py` | `ensure_xdg_runtime_dir()`, `load_suite_version()`, `resolve_target_user()`, `load_gui_prefs()`, `save_gui_prefs()`, `build_badge_stylesheet()`, `ModernStyleSheet`, `MODULE_BADGES` | Resolves `REPO_ROOT`, invoking user under `sudo`/`pkexec`, version from `../VERSION`, persistent UI zoom/console state (`GUI_PREFS_FILE`), zoomable QSS, and RGBA monogram badges. |
| `src/ansi.py` | `ANSIColorConverter.to_html(text)` | Escapes raw HTML, strips cursor sequences, and converts ANSI SGR color/bold codes into HTML `<span>` styling. |
| `src/system_inspector.py` | `SystemInspector.get_system_summary()`, `SysInfoWorker` | Rootless async collector reading `/etc/os-release`, `uname`, PID 1 init (`systemd` vs SysVinit), `/proc/cpuinfo`, `/proc/meminfo`, and `nvidia-smi`/`lspci`. |
| `src/module_detector.py` | `ModuleDetector.check_*()`, `StatusAuditWorker` | Provides 24 rootless module status checks (`INSTALLED`, `STOPPED`, `PARTIAL`, `NOT_INSTALLED`) executed asynchronously on `QThread`. |
| `src/modules_catalog.py` | `MODULES_CONFIG` | Declarative metadata registry (commands, tags, install paths, privileges, CLI guides, and upstream credits) for all 24 modules. |
| `src/autostart.py` | `AutostartManager.AUTOSTART_ITEMS`, `AutostartManager.get_mode(item)` | Queries `--autostart status` / `autostart status` across 12 toggleable services/utilities and distinguishes `ENABLED` vs `MANUAL`. |
| `src/widgets.py` | `CleanNoFocusProxyStyle`, `ModuleCardWidget` (`apply_zoom()`) | Suppresses dotted focus marquees and renders zoomable module cards with crisp gradient monogram badges and dynamic status controls. |
| `src/dialogs.py` | `ModuleDetailsDialog`, `SettingsDialog` (`_toggle_desktop_icon()`) | Implements the zoom-aware 4-tab details modal, 1-click Desktop shortcut icon management, and per-app startup configurator. |
| `src/main_window.py` | `MainWindow` (`set_zoom()`, `toggle_console_visibility()`, `toggle_console_expand()`, `run_suite_update()`, `_save_prefs()`) | Hosts header controls, persisted UI zoom, 1-click updater, category & status filter pills, responsive grid, and bottom `QProcess` console. |

---

## Quick Start & Setup Guide (`manager.sh`)

### 1. Launch from Terminal (Rootless & Automated Isolation)
You can launch the GUI Manager directly from the repository root (`manager.sh` delegates seamlessly to `Setup-GUI-Manager/setup-manager.sh`):
```bash
./manager.sh
```
Or from the module directory:
```bash
cd Setup-GUI-Manager
./setup-manager.sh
```
> **Self-Managing Shared Virtual Environment (`.venv`)**:
> On first run, `setup-manager.sh` automatically creates a shared Python virtual environment at the repository root (`.venv`), links system packages with 0s overhead, and verifies or installs PySide6 rootlessly. This virtual environment is shared across all Python tools in the suite (`Setup-GUI-Manager`, `Setup-Battery-Monitor`, `Setup-Brightness`, `Setup-Hinglish`). You do **not** need to manually activate `.venv` or run `pip`.

### 2. Create a Clickable Desktop Shortcut Icon (`~/Desktop`)
Put a clickable launch icon directly on your desktop (resolving localized desktop directories via `xdg-user-dir DESKTOP` and marking it trusted on XFCE/GNOME via `gio` so double-clicking launches cleanly without security prompts):
```bash
./manager.sh --desktop-icon
```
*(You can also click **⚙ Settings → 🖥 Create Desktop Icon** or **Remove** directly inside the GUI.)*

To remove only the Desktop shortcut later:
```bash
./manager.sh --remove-desktop-icon
```

### 3. Install Menu Entry, Global Command & Desktop Icon
- **Rootless user-space install** (creates `~/.local/share/applications/debian-dev-manager.desktop`, `~/.local/bin/debian-dev-manager`, and Desktop icon):
  ```bash
  ./manager.sh --install
  ```
- **System-wide install for all users** (`/usr/local/bin/debian-dev-manager` + `/usr/share/applications/debian-dev-manager.desktop` + Desktop icon):
  ```bash
  sudo ./manager.sh --install
  ```
After installing, you can launch **Debian Dev Suite Manager** from your desktop icon, application menu, or anywhere in a terminal using `debian-dev-manager`.

### 4. Non-Root Diagnostic Health Check & Venv Prep
```bash
./manager.sh --status        # Check Python, .venv, PySide6, Display, Menu/Desktop icons & pkexec
./manager.sh --create-venv   # Pre-build isolated .venv with PySide6 without opening GUI
```

### 5. Clean Uninstallation of Shortcuts & Wrappers
```bash
./manager.sh --uninstall         # Removes user-space shortcuts, Desktop icon & ~/.local/bin wrapper
sudo ./manager.sh --uninstall    # Also removes system-wide /usr/share & /usr/local/bin entries
```

---

## How to Update Debian Dev Suite

Debian Dev Suite keeps **zero background telemetry**—it never checks remote servers automatically in the background. Whenever a new version or new tool modules are released, update cleanly using either the GUI or CLI:

### Option A: 1-Click Update in the GUI Manager
1. Open the GUI Manager (`./manager.sh` or double-click the Desktop icon).
2. Click the green **`⬆ Update`** button in the top bar and confirm.
3. Live progress streams into the bottom console, then refreshes your displayed version and all module statuses. *(If Python GUI files were updated, close and reopen `manager.sh` to load the new interface.)*

### Option B: CLI Update (`./manager.sh --check-update` / `--update`)
```bash
./manager.sh --check-update   # Preview pending remote commits without modifying local files
./manager.sh --update         # Fetch & fast-forward pull updates cleanly
```

### How Safe Updating Works
- Runs git with `GIT_TERMINAL_PROMPT=0` and `ssh -o BatchMode=yes` so it never hangs waiting on passphrases in graphical sessions.
- If your `origin` remote uses `git@github.com:...` and SSH keys are locked/unloaded, it automatically falls back to read-only `https://github.com/...` for `fetch` and fast-forward pull.
- Refuses to overwrite modified tracked files (`git status --porcelain --untracked-files=no`), leaving untracked local notes untouched while executing `git pull --ff-only`.
- Automatically syncs `.venv` and refreshes your `~/Desktop/debian-dev-manager.desktop` icon if installed.
- If you are on a custom local branch that diverged from `origin/main`, update manually with `git pull --rebase origin main`.

---

## Command-Line Usage

```text
Debian Dev Suite GUI Manager — Command Line Interface

Usage:
  ./setup-manager.sh [OPTION]

Options:
  (no arguments), --launch, -l   Launch Debian Dev Suite Manager GUI (auto-initializes .venv)
  --status, -s                   Check GUI dependencies, Python bindings & desktop integration
  --desktop-icon                 Create clickable shortcut icon on Desktop (~/Desktop)
  --remove-desktop-icon          Remove Desktop shortcut icon cleanly
  --update                       Pull latest fast-forward suite updates & sync .venv/shortcuts
  --check-update                 Check if upstream updates exist without modifying local files
  --create-venv, --venv          Explicitly create or refresh isolated Python virtual environment (.venv)
  --install, -i                  Install app menu shortcut, Desktop icon & 'debian-dev-manager' command
  --uninstall, -u                Remove desktop shortcuts, Desktop icon & symlinks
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
