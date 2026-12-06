# Feature Release, Python Modularization & Stability Summary

**Release:** `v1.2.0` • **Date:** 2026-12-06

Comprehensive, concise summary of all new lightweight developer modules, Conky autostart fixes, per-app startup settings, Python multi-file modularization (`main.py` + `src/`), unified LibreChat CLI tooling, and documentation updates introduced across **Debian Dev Suite** on `feature/add-more-tools-setup`.

---

## 1. Curated Lightweight Developer Modules & Tools

- **Extended Developer Tools** — [Setup-Dev-Tools/setup-dev-tools.sh](../Setup-Dev-Tools/setup-dev-tools.sh), [Setup-Dev-Tools/README.md](../Setup-Dev-Tools/README.md)
  - Added `fd` (`fd-find` apt + `~/.local/bin/fd` symlink / `sharkdp/fd` GitHub tarball fallback), `xh` (`ducaale/xh` musl tarball HTTP client), and `delta` (`git-delta` apt / `dandavison/delta` musl tarball with `core.pager = delta`), expanding audited developer utilities to `14` tools.
- **4 New Modular `Setup-*` Packages** *(all supporting `--install`, rootless `--status`, `--uninstall`, `--autostart [on|off|status]`, dual `systemd` & `SysVinit`, and full `README.md` documentation)*:
  - **Low-RAM Freeze Protection** — [setup-lowram-boost.sh](../Setup-LowRAM-Boost/setup-lowram-boost.sh), [Setup-LowRAM-Boost/README.md](../Setup-LowRAM-Boost/README.md): Installs and tunes `earlyoom` + `zram-tools` (`LZ4`/`ZSTD` compressed swap) with ~2 MB idle RAM overhead.
  - **Host Firewall & App Sandbox** — [setup-firewall-sandbox.sh](../Setup-Firewall-Sandbox/setup-firewall-sandbox.sh), [Setup-Firewall-Sandbox/README.md](../Setup-Firewall-Sandbox/README.md): Configures deny-incoming `ufw` + `gufw` GUI rules (preserving `127.0.0.1` loopback services) and `firejail` namespace sandboxing.
  - **Offline Secret & SSH Vault** — [setup-secrets.sh](../Setup-Secrets/setup-secrets.sh), [Setup-Secrets/README.md](../Setup-Secrets/README.md): Deploys offline `keepassxc` (`.kdbx` vaults) with hardened `0700` `~/.ssh` permissions and zero cloud telemetry.
  - **Lightweight Capture Suite** — [setup-capture.sh](../Setup-Capture/setup-capture.sh), [Setup-Capture/README.md](../Setup-Capture/README.md): Installs native Qt `flameshot` annotation and low-CPU X11 `simplescreenrecorder` with manual/tray autostart control.

---

## 2. Conky Reboot Autostart Fix & Per-App Startup Settings

- **Conky Autostart Overhaul** — [Setup-Detailed-Conky.sh](../Setup-Detailed-Conkey/Setup-Detailed-Conky.sh)
  - Resolved stale `Exec=` paths in `~/.config/autostart/conky.desktop` and honored the `delayed` 3-second desktop settle delay in `--start`.
  - Added `_write_conky_autostart_entries()`, `manage_autostart [on|off|status]` (`--autostart`), `~/.local/bin/detailed-conky` target link, automatic stale-path self-healing inside `do_start()`, `X-GNOME-Autostart-Delay=3`, and SysVinit / MX Linux / antiX startup integration.
- **Suite-Wide `--autostart` Controls** — [setup-brightness.sh](../Setup-Brightness/setup-brightness.sh), [setup-GoogleDrive.sh](../Setup-GDrive/setup-GoogleDrive.sh), [forgejo-localhost.sh](../Setup-Local-GitHub/forgejo-localhost.sh)
  - Added/fixed `--autostart [on|off|status]` across core desktop/service modules and fixed `forgejo-localhost.sh` first-run user-service enablement plus `$TARGET_HOME` status lookups in `setup-GoogleDrive.sh`.
- **GUI Manager Settings & Module Wiring** — [Setup-GUI-Manager/main.py](../Setup-GUI-Manager/main.py), [Setup-GUI-Manager/src/autostart.py](../Setup-GUI-Manager/src/autostart.py), [Setup-GUI-Manager/src/dialogs.py](../Setup-GUI-Manager/src/dialogs.py), [Setup-Doctor/doctor.sh](../Setup-Doctor/doctor.sh)
  - Added `⚙ Settings` header button opening `SettingsDialog` backed by `AutostartManager` across `10` toggleable apps/services (*Auto-Start on Boot/Login* vs *Manual Start Only*, plus *Recommended Desktop Defaults* and *Minimal RAM* presets).
  - Registered all `21` modules in `MODULES_CONFIG`, added Conky start/stop controls, updated `ModuleDetector.check_dev_tools()` to audit `14` tools, and registered checks `#17–#20` in `Setup-Doctor/doctor.sh`.

---

## 3. Standard Python Multi-File Architecture (`main.py` + `src/`)

Replaced monolithic Python scripts with clean `main.py` + `src/` packages, per-module [pyrightconfig.json](../pyrightconfig.json) configs, and comprehensive docstrings/README architecture tables:

- **GUI Manager** — [Setup-GUI-Manager/main.py](../Setup-GUI-Manager/main.py), [Setup-GUI-Manager/src/](../Setup-GUI-Manager/src), [setup-manager.sh](../Setup-GUI-Manager/setup-manager.sh)
  - Split `setup-manager.py` into `constants.py`, `ansi.py`, `system_inspector.py`, `module_detector.py`, `modules_catalog.py`, `autostart.py`, `widgets.py`, `dialogs.py`, and `main_window.py`.
  - Fixed `QMainWindow::closeEvent()` `RuntimeError` race on deleted `SysInfoWorker` (`_clear_sysinfo_worker()`, `_is_worker_running()`, `_stop_worker()`, `_closing` timer guard).
- **Brightness Controller** — [Setup-Brightness/main.py](../Setup-Brightness/main.py), [Setup-Brightness/src/](../Setup-Brightness/src), [setup-brightness.sh](../Setup-Brightness/setup-brightness.sh)
  - Split `brightness-controller.py` into `config.py`, `display_manager.py`, `hardware.py`, `warmth.py`, `cli.py`, and `gui.py`; updated symlinks and unit/telemetry checks to scan `main.py` + `src/*.py`; modernized Qt6 enum references.
- **Easy Hindi Typing Server** — [Setup-Hinglish/main.py](../Setup-Hinglish/main.py), [Setup-Hinglish/src/](../Setup-Hinglish/src), [easy-hindi-typing.sh](../Setup-Hinglish/easy-hindi-typing.sh), [test_suite.sh](../Setup-Hinglish/test_suite.sh)
  - Extracted `easy-hindi-typing/server.py` into `config.py`, `handler.py`, `network.py`, and `server.py` with `--web-dir` support and canonical app-dir syncing.
- **LibreChat Unified Tools CLI** — [Setup-Libre-Chat/tools/main.py](../Setup-Libre-Chat/tools/main.py), [Setup-Libre-Chat/tools/librechat_tools/](../Setup-Libre-Chat/tools/librechat_tools), [Setup-Libre-Chat/README.md](../Setup-Libre-Chat/README.md)
  - Added unified `tools/main.py` CLI wrapping `folders`, `images`, `gemini`, and `meilisearch` subcommands while keeping existing wrapper scripts intact.
  - Fixed missing `import sys` in [chatgpt_images_cli.py](../Setup-Libre-Chat/tools/librechat_tools/cli/chatgpt_images_cli.py) and cleaned type annotations in `json_exporter.py` and `html_to_md.py`.

---

## 4. Verification Results

All checks below passed cleanly on branch `feature/add-more-tools-setup`:

| Check / Suite | Scope | Result |
| :--- | :--- | :--- |
| `bash -n` | All 28 `.sh` scripts | **28 / 28 passed** |
| `.venv/bin/python -m py_compile` | All 56 `.py` files | **56 / 56 passed** |
| `node --check` | All 3 `.js` files (`Setup-Hinglish`) | **3 / 3 passed** |
| `pyrefly check` | Root + GUI Manager + Brightness + Hinglish | **0 errors** |
| [Setup-Hinglish/test_suite.sh](../Setup-Hinglish/test_suite.sh) | Transliteration, CLI, CSP/CDN, DOM | **26 / 26 passed** |
| [Setup-Brightness/setup-brightness.sh](../Setup-Brightness/setup-brightness.sh) `--test` | AST, network audit, regex, warmth, CLI | **6 / 6 passed** |
| [Setup-Virtual-Box/test_suite.sh](../Setup-Virtual-Box/test_suite.sh) | Dry-runs, SHA256 verification, uninstall | **8 / 8 passed** |
| [doctor.sh](../doctor.sh) | Master environment & 21-module audit | **0 failures** |
| Offscreen PySide6 & CLI smoke tests | `Setup-GUI-Manager`, `Setup-Brightness`, `Setup-Libre-Chat/tools/main.py` | **All passed** |
