# Maintenance Release: `llama-server` Detection & Graceful Stop v1.4.1

**Release:** `v1.4.1` • **Date:** 2026-12-24

Patch release fixing `Setup-LLAMA-CPP (Modern)` status detection, launcher resolution, and graceful shutdown in **Debian Dev Suite Manager** (`v1.4.0` → `v1.4.1`) on branch `minor-bug-fixes`.

---

## 1. Bug Fixes

- **Accurate `Setup-LLAMA-CPP (Modern)` Status Detection** — [Setup-GUI-Manager/src/module_detector.py](../Setup-GUI-Manager/src/module_detector.py)
  - Updated `ModuleDetector.check_llama_cpp()` to detect `run-llama-server` in both `~/.local/bin/run-llama-server` and `~/llama-bin/run-llama-server` (dynamic `USER_HOME`, zero hardcoding).
  - Returns `STATUS_STOPPED` (`Installed, server stopped (...)`) whenever port `127.0.0.1:8080` is closed, eliminating the false `✔ RUNNING` badge and visible `■ Stop` button on stopped installations.
- **Portable `llama-server` Start & Graceful Stop** — [Setup-GUI-Manager/src/modules_catalog.py](../Setup-GUI-Manager/src/modules_catalog.py)
  - Updated `start_cmd` to check `$HOME/.local/bin/run-llama-server`, `$HOME/llama-bin/run-llama-server`, and `$PATH`.
  - Replaced bare `pkill -x llama-server` (which exited with code `1` when stopped) with a portable `/proc` matcher (`comm == 'llama-server'` or `exe` ending in `/llama-server`, excluding its own PID) that sends `SIGTERM`, waits up to 2s, escalates to `SIGKILL` only if still alive, and exits `0` cleanly with clear status output whether running or already stopped.

---

## 2. Version & Documentation Updates

- Bumped [VERSION](../VERSION) from `1.4.0` to `1.4.1` (linked by `Setup-GUI-Manager/VERSION`).
- Updated version badges/references in [README.md](../README.md) and [Setup-GUI-Manager/README.md](../Setup-GUI-Manager/README.md).
- Added this release note summary at [docs/release-v1.4.1-summary.md](release-v1.4.1-summary.md).

---

## 3. Verification Summary

| Check / Suite | Result |
| :--- | :--- |
| `ModuleDetector.check_llama_cpp()` | Returns `STOPPED \| Installed, server stopped (2 .gguf models)` |
| `stop_cmd` (already stopped) | Exit `0` — `[INFO] llama-server is not currently running.` |
| `stop_cmd` (active `llama-server` process) | Exit `0` — cleanly terminated via `SIGTERM` |
| `Setup-GUI-Manager/tests` | **4 / 4 unit tests OK** |
| `--version` & `doctor.sh --status` | Reports `v1.4.1` consistently |
| Relative Markdown link check | **0 broken links** |
