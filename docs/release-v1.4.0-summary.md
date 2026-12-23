# Feature & Security Release: Hardening, Profiles & UX v1.4.0

**Release:** `v1.4.0` • **Date:** 2026-12-23

Concise summary of security hardening, bug fixes, new user features, standards compliance, licensing documentation, and version bump (`v1.3.1` → `v1.4.0`) on branch `bug-fixes-enhancements-optimizations`.

---

## 1. New Features & UX Enhancements

- **Brightness Customizable Presets & 2 Custom Profile Slots** — [Setup-Brightness/src/config.py](../Setup-Brightness/src/config.py), [cli.py](../Setup-Brightness/src/cli.py), [gui.py](../Setup-Brightness/src/gui.py)
  - Customize default values for Daylight, Office, Evening, Night, and Ultra-Dim (`Set Preset Default` / `Reset Presets`, CLI `--save-preset` / `--reset-presets`).
  - Added two independent saved custom profiles (**Profile 1** & **Profile 2**) in GUI, system tray menu, and CLI (`--save-profile {1,2}`, `--load-profile {1,2}`), preserved separately from the startup default profile.
- **Single-Instance Window Raising (Zero Extra Dependencies)** — [Setup-Brightness/src/gui.py](../Setup-Brightness/src/gui.py), [Setup-Battery-Monitor/src/gui.py](../Setup-Battery-Monitor/src/gui.py), [Setup-GUI-Manager/main.py](../Setup-GUI-Manager/main.py)
  - Replaced optional `QtNetwork` IPC with `fcntl.flock` + POSIX `SIGUSR1` + `QTimer` so only one tray icon/window runs per app and clicking **Open** raises and un-minimizes the existing window.
- **GUI Manager Quick Mode Checkboxes** — [Setup-GUI-Manager/src/widgets.py](../Setup-GUI-Manager/src/widgets.py), [main_window.py](../Setup-GUI-Manager/src/main_window.py), [constants.py](../Setup-GUI-Manager/src/constants.py)
  - Added persisted inline checkboxes on **Setup-Capture** (`Open Video Recorder (SSR) instead of Screenshot`) and **Setup-Drawing** (`Open KolourPaint instead of Xournal++`), keeping the **Settings** dialog focused on startup behavior.
- **Hinglish Multi-Candidate Suggestions** — [Setup-Hinglish/easy-hindi-typing/transliterate.js](../Setup-Hinglish/easy-hindi-typing/transliterate.js), [app.js](../Setup-Hinglish/easy-hindi-typing/app.js)
  - Expanded suggestion ranking up to 10 candidates (medial halant drops, nukta-free forms, `ऋषि`, `श्रीमान`, vowel-length options), blocked invalid `अा` matra sequence, and ignored pure digits in the editor popup.
- **Hardware-Based Single-Active `llama.cpp` Variant** — [Setup-LLAMA-CPP/setup-LLAMA.CPP.sh](../Setup-LLAMA-CPP/setup-LLAMA.CPP.sh), [Setup-LLAMA-CPP-LEGACY/setup-LLAMA.CPP.sh](../Setup-LLAMA-CPP-LEGACY/setup-LLAMA.CPP.sh), [Setup-Doctor/doctor.sh](../Setup-Doctor/doctor.sh)
  - Automatically recommends Modern vs Legacy based on CPU/RAM/AVX and enforces one active installed variant at a time via `~/.local/share/dev-setups/llama-cpp-variant`.
- **Optional MongoDB Auth Password in LibreChat** — [Setup-Libre-Chat/setup-librechat.sh](../Setup-Libre-Chat/setup-librechat.sh), [docker-compose.yml](../Setup-Libre-Chat/docker-compose.yml)
  - Lets users pick a MongoDB password or auto-generates a 192-bit random password stored in `.env` (`0600`), enables `mongod --auth`, generates `MEILI_MASTER_KEY`, and moves MeiliSearch behind the `search` Compose profile.

---

## 2. Security, Privacy & Bug Fixes

- **Security & Data-Loss Hardening**: Narrowed `chown` scope in `setup-dev-tools.sh` (preventing Podman subuid corruption), added SHA256 verification + pinned `zoxide`, fixed URL-encoding bypass in `Setup-Hinglish/src/handler.py`, enforced loopback-only `--host` in `server.py`, moved PID/logs out of `/tmp`, switched backlight rules to `video`-group `0664` (dropped `0666` & SUID `brightnessctl`), added offline CSP to `Setup-MD-Viewer`, added path-traversal & SVG sanitization in `Setup-Libre-Chat/tools/`, guarded destructive `--uninstall --yes` prompts in `LLAMA-CPP` & `VirtualBox`, fixed `rclone.conf` `umask 077`, `geany-copilot.conf` `0600` + curl `-K` auth file, SSH lockout check for `ufw`, and `--drive-use-trash=true`.
- **Core Bug Fixes & Standards**: Fixed `MIN_GAMMA`/`MAX_GAMMA` `NameError` in `Setup-Brightness/src/gui.py`, elevated `Setup-Capture` GUI install via `pkexec` with APT refresh, fixed literal `\n` in `conky.conf`, fixed `EARLYOOM_ARGS` quoting, GRUB single-quote handling, Forgejo `audit` exit code, VirtualBox extpack install + `pkill -x` + SysVinit uninstall, `mongosh` `stdin` piping & `dry_run=True`, `.tmux.conf.bak` overwrite, `trap RETURN`, `doctor.sh` timeouts/locale/exit codes, and migrated `setup-GoogleDrive.sh` + `sync-time.sh` to `#!/usr/bin/env bash` + `set -euo pipefail`.

---

## 3. Licensing, Attribution & Tests

- Added root MIT [LICENSE](../LICENSE) and comprehensive [Third-Party.md](../Third-Party.md) with upstream authors, official URLs, SPDX licenses, and trademark acknowledgments.
- Added `Setup-GUI-Manager/tests/test_gui_manager.py` and expanded Brightness & Hinglish regression tests.
- Fixed stale links in [docs/bug-fixes-and-enhanecments.md](bug-fixes-and-enhanecments.md) and aligned `eza` (`EUPL-1.2`) and `Forgejo` (`GPL-3.0-or-later`) license strings in `modules_catalog.py`.

---

## 4. Verification Summary

| Check / Suite | Result |
| :--- | :--- |
| `bash -n` & `set -euo pipefail` (all 32 `.sh` scripts) | **32 / 32 passed** |
| `python3 -m py_compile` (all 69 `.py` files) | **69 / 69 passed** |
| `node --check` (all 3 `.js` files) | **3 / 3 passed** |
| `Setup-Battery-Monitor` `--test` | **3 / 3 (7 unit tests OK)** |
| `Setup-Brightness` `--test` | **4 / 4 (6 unit tests OK)** |
| `Setup-Hinglish/test_suite.sh` | **28 / 28 passed** |
| `Setup-Virtual-Box/test_suite.sh` | **8 / 8 passed** |
| `Setup-GUI-Manager/tests` | **4 / 4 unit tests OK** |
| Relative Markdown link check | **0 broken links** |
| `Setup-Doctor/doctor.sh --status` | **27 pass, 1 warn, 0 fail** |
