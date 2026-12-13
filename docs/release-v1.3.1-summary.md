# Maintenance Release: Bugfixes, Enhancements & Optimizations v1.3.1

**Release:** `v1.3.1` • **Date:** 2026-12-13

Concise summary of bugfixes, dual-init hardening, bash/Python modularization, version updates (`v1.3.0` → `v1.3.1`), and verification across **Debian Dev Suite** on branch `bugfixes-enhancements-and-optimizations`.

---

## 1. Battery Monitor Single-Notification & CLI Modularization (`v1.1.0`)

- **In-Place Notification Replacement** — [Setup-Battery-Monitor/src/sound_alert.py](../Setup-Battery-Monitor/src/sound_alert.py)
  - Updated `SoundAlertEngine.notify()` (`replace: bool = True`) to detect `notify-send --print-id` / `--replace-id` support (`_supports_replace_id()`), track the active notification ID in memory and `$XDG_RUNTIME_DIR/battery-monitor-notify.id` (`0600`), and send `-r <id>` plus `x-canonical-private-synchronous:battery-monitor` so repeated Low, Critical, and AC-Connected alerts update one notification in place rather than stacking.
  - Added automatic retry without `-r` if a stale ID is rejected and seamless fallback for older `notify-send` releases lacking `--replace-id`.
- **CLI & Test Extraction** — [Setup-Battery-Monitor/src/cli.py](../Setup-Battery-Monitor/src/cli.py), [Setup-Battery-Monitor/setup-battery-monitor.sh](../Setup-Battery-Monitor/setup-battery-monitor.sh), [Setup-Battery-Monitor/tests/test_battery_monitor.py](../Setup-Battery-Monitor/tests/test_battery_monitor.py)
  - Added `--init` CLI flag (`build_parser()`, `run_cli()`) to initialize default config and built-in WAV chimes without inline Python heredocs in `setup-battery-monitor.sh`.
  - Extracted all inline Python test blocks into stdlib `unittest` (`TestConfigManager`, `TestSoundAlertEngine`, `TestBatteryMonitorDaemon`), included `tests` in [pyrightconfig.json](../Setup-Battery-Monitor/pyrightconfig.json), and narrowed exception handlers in `monitor.py`, `battery_reader.py`, and `config.py`.

---

## 2. Dual-Init Fixes & Script Optimization

- **VirtualBox Dual-Init & Service Loop** — [Setup-Virtual-Box/setup_virtualbox_secure.sh](../Setup-Virtual-Box/setup_virtualbox_secure.sh)
  - Guarded `systemctl list-unit-files`, `stop`/`disable`/`mask`/`enable`, and `systemctl is-active` behind `command -v systemctl && [[ -d /run/systemd/system ]]`, added SysVinit `/etc/init.d/` + `service`/`update-rc.d` fallbacks, and consolidated the 3 service-hardening blocks into a single loop.
- **Forgejo Localhost Dual-Init Guards** — [Setup-Local-GitHub/forgejo-localhost.sh](../Setup-Local-GitHub/forgejo-localhost.sh)
  - Guarded `systemctl --user daemon-reload` and `disable` calls with `command -v systemctl && [[ -d /run/systemd/system ]]`.
- **Brightness Modular Tests & Desktop Helper (`v1.0.1`)** — [Setup-Brightness/setup-brightness.sh](../Setup-Brightness/setup-brightness.sh), [Setup-Brightness/tests/test_brightness.py](../Setup-Brightness/tests/test_brightness.py)
  - Extracted inline Python tests into stdlib `unittest` (`TestBrightnessController`), added `tests` to [pyrightconfig.json](../Setup-Brightness/pyrightconfig.json), and deduplicated 3 `.desktop` `Exec=` Python heredocs into `_patch_desktop_exec()`.
- **GUI Manager Installer Deduplication** — [Setup-GUI-Manager/setup-manager.sh](../Setup-GUI-Manager/setup-manager.sh)
  - Replaced duplicated root/user icon installs, inline Python `.desktop` heredocs, and `eval` launcher wrappers with shared helpers `_install_icons()`, `_install_desktop_entry()`, and `_write_manager_wrapper()`.

---

## 3. Version & Documentation Updates

- Bumped [VERSION](../VERSION) from `1.3.0` to `1.3.1`, and updated version references in [README.md](../README.md) and [Setup-GUI-Manager/README.md](../Setup-GUI-Manager/README.md).
- Bumped module CLI versions in [Setup-Battery-Monitor/src/cli.py](../Setup-Battery-Monitor/src/cli.py) (`v1.0.0` → `v1.1.0`) and [Setup-Brightness/src/cli.py](../Setup-Brightness/src/cli.py) (`v1.0.0` → `v1.0.1`).

---

## 4. Verification Summary

| Check / Suite | Scope | Result |
| :--- | :--- | :--- |
| `bash -n` | All `32` `.sh` scripts across repository | **32 / 32 passed** |
| `python3 -m py_compile` | All `68` `.py` files across repository | **68 / 68 passed** |
| [Setup-Battery-Monitor/setup-battery-monitor.sh](../Setup-Battery-Monitor/setup-battery-monitor.sh) `--test` | Syntax, 0-network audit, `unittest` (`7` tests) | **3 / 3 passed (`7` unit tests OK)** |
| [Setup-Brightness/setup-brightness.sh](../Setup-Brightness/setup-brightness.sh) `--test` | AST, 0-network audit, `unittest` (`3` tests), CLI | **4 / 4 passed (`3` unit tests OK)** |
| [Setup-Virtual-Box/test_suite.sh](../Setup-Virtual-Box/test_suite.sh) | Help, dry-run, SHA256 verification, uninstall | **8 / 8 passed** |
| [Setup-Hinglish/test_suite.sh](../Setup-Hinglish/test_suite.sh) | Transliteration, CLI, CDN/CSP, DOM | **26 / 26 passed** |
| `--version` & [Setup-Doctor/doctor.sh](../Setup-Doctor/doctor.sh) | `v1.3.1` suite resolution, `v1.1.0`, `v1.0.1`, rootless `--status` | **All passed** |
