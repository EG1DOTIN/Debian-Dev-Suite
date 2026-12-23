# Bug Fixes, Enhancements & Optimizations

**Release:** `v1.1.0` • **Date:** 2026-12-04

Comprehensive, concise summary of all fixes, security/privacy hardening, rule-compliance upgrades, and performance optimizations applied across **Debian Dev Suite** (organized in execution priority order).

---

## 1. Security, Privacy & XSS Hardening

- **Markdown Viewer** — [Setup-MD-Viewer/setup-md-viewer.sh](../Setup-MD-Viewer/setup-md-viewer.sh)
  - Removed external `cdn.jsdelivr.net` Mermaid network import to guarantee zero-telemetry offline execution; uses local `window.mermaid` if present with `securityLevel: 'strict'`.
  - Escaped document titles (`html.escape(..., quote=True)`), fixed `<body...>` `class="markdown-body"` injection and last-`</body>` lookup (`rfind`), guarded `localStorage`, and ignored modifier keys on keyboard shortcuts (`T`/`W`/`?`).
  - Upgraded to `set -euo pipefail`, added `PKEXEC_UID`/`SUDO_USER` home resolution, Pandoc `<3.0` `--self-contained` fallback, non-root `--install` destination fixes, private `~/.cache/pandoc-md-viewer` previews instead of `/tmp`, `[ -t 0 ]` prompt guard on `--uninstall`, and accurate `show_status()`.
- **LibreChat Custom Viewer** — [Setup-Libre-Chat/index.html](../Setup-Libre-Chat/index.html)
  - Added `escapeHtmlAttr()` and `sanitizeImageSrc()` in `openImageInViewerTab()`, revoked temporary blob URLs with `URL.revokeObjectURL()`, and removed a stray `</style>` tag.
- **Easy Hindi Typing HTTP Server** — [Setup-Hinglish/src/handler.py](../Setup-Hinglish/src/handler.py) (formerly `easy-hindi-typing/server.py`)
  - Switched to `ThreadingHTTPServer`, blocked internal/hidden paths (`_is_forbidden_path()` for `server.py`, `.desktop`, dotfiles, `__pycache__`, `.pyc`, and out-of-root symlinks), disabled directory listings (`403`), enforced an offline `Content-Security-Policy` header, added non-loopback `--host` warning, and verified `is_easy_hindi_instance()` before reusing an active port.
- **Developer Tools Installer** — [Setup-Dev-Tools/setup-dev-tools.sh](../Setup-Dev-Tools/setup-dev-tools.sh)
  - Upgraded both main script and generated `ai` helper to `set -euo pipefail`; removed `sudo -u ... curl | sh` privilege mistakes on `uv`/`fnm`/`zoxide` in favor of `mktemp -d` + `run_as_target_user`; replaced static `/tmp/*.tar.gz` archives with private `mktemp -d` + `curl -fsSL`; added `.bashrc` backups, Docker dual-init (`systemd` & `update-rc.d`) support, `[ -t 0 ]`/`-y` flags, and ownership fixes under `sudo`/`pkexec`.
- **Geany IDE & Copilot Lua** — [Setup-Geany/setup-geany.sh](../Setup-Geany/setup-geany.sh)
  - Upgraded to `#!/usr/bin/env bash` and `set -euo pipefail` with `PKEXEC_UID`/`SUDO_USER` ownership fixes, updated default AI endpoint to `127.0.0.1:8080`, hardened `copilot.lua` and `copilot-explain.lua` (`shell_quote()`, JSON control-char escaping, brace/escape-aware string extractor, nil checks), and added `[ -t 0 ]` checks.

---

## 2. GUI Master Control Center & Doctor Diagnostics

- **GUI Manager Launcher & Docs** — [Setup-GUI-Manager/setup-manager.sh](../Setup-GUI-Manager/setup-manager.sh), [Setup-GUI-Manager/README.md](../Setup-GUI-Manager/README.md)
  - Fixed `PKEXEC_UID` ownership handling, unbound `$DISPLAY` under `set -u`, unbacked `.desktop` edits (now uses `cp -p` backup + Python path update), non-root guard in `--uninstall`, clean arg forwarding, and `README.md` counts/ports (`17` modules, port `8765`).
- **GUI Manager PySide6 App** — [Setup-GUI-Manager/main.py](../Setup-GUI-Manager/main.py) (formerly `setup-manager.py`)
  - Moved startup hardware inspection and all module status checks to background `QThread` workers (`SysInfoWorker`, `StatusAuditWorker`) so the UI never freezes.
  - Fixed `ANSIColorConverter.to_html()` reset/style chaining (`\033[0;32m`) and whitespace preservation (`white-space:pre-wrap`); capped live console history (`setMaximumBlockCount(5000)`); handled `QProcess.errorOccurred`, `closeEvent`, empty Enter in `send_terminal_input()`, `pkexec` argument preservation, and race-free `stop_current_process()`.
  - Fixed false-positive module status checks (`LibreChat`, `Brightness`, `Hinglish`), added `:8080` server detection for `llama-cpp`, aligned `MODULES_CONFIG` root flags/URLs (`8765` for Hinglish, `--status` for `llama-cpp-legacy`), escaped dialog HTML, computed header/category totals dynamically (`17`), removed `shell=True` in GUI launch, and added `argparse` `--version`/`--help`.
- **Master Doctor Diagnostics** — [Setup-Doctor/doctor.sh](../Setup-Doctor/doctor.sh)
  - Enabled `set -euo pipefail`, added `PKEXEC_UID` home resolution, documented `--status`/`-s` in `--help`, fixed `VECTOR_EXTS` leading whitespace, removed false-positive repo file checks, and added checks for `Setup-LLAMA-CPP-LEGACY`, `llama-server :8080`, `fnm`, and Geany dark theme counts.

---

## 3. Brightness Controller & Hinglish Engine

- **Brightness GUI/CLI** — [Setup-Brightness/main.py](../Setup-Brightness/main.py) (formerly `brightness-controller.py`), [Setup-Brightness/setup-brightness.sh](../Setup-Brightness/setup-brightness.sh)
  - Fixed missing `Path` import in `launch_gui()`, `Gamma:` `split(":", 1)`, tray mouse-wheel `eventFilter`, multi-display sync in `on_rgb_slider_changed()`, clamped software label sync on hardware-fallback dimming, `blockSignals` + full restore in `apply_saved_dict()`, safe window minimization when no tray exists, headless `--hw-*` CLI support without X11 `$DISPLAY`, atomic `0o600` profile writes, `shutil.which()`, and argument-array `pkexec` instead of `shell=True`.
  - Updated setup script to use `TARGET_HOME`, standard XDG icon directories, `importlib` module tests, `/etc/init.d/brightness` timestamped backups, `[ -t 0 ]`/`--yes` uninstall safety, and resolved `.desktop` `Exec=` paths for user-local installs.
- **Hinglish Engine & Launchers** — [transliterate.js](../Setup-Hinglish/easy-hindi-typing/transliterate.js), [words.js](../Setup-Hinglish/easy-hindi-typing/words.js), [app.js](../Setup-Hinglish/easy-hindi-typing/app.js), [easy-hindi-typing.sh](../Setup-Hinglish/easy-hindi-typing.sh), [hinglish-to-hindi-typing.sh](../Setup-Hinglish/hinglish-to-hindi-typing.sh), [test_suite.sh](../Setup-Hinglish/test_suite.sh)
  - Fixed case folding so retroflex `T/D/N/R` work, removed broken trailing-`a` pattern collisions, added `shr`, fixed `endsWith` mid-word / `'oon'` (`kanoon`) anusvara false triggers, resolved `'ri'` matra conflicts (`priya` -> `प्रिया`) with initial `ऋ` candidate (`rishi` -> `ऋशि`), and merged the duplicate `"do"` key in `words.js`.
  - Cached mirror CSS in `app.js`, dismissed stale popups in `insertTextAtCursor()`, and guarded `localStorage`.
  - Scoped PID/log files per UID, resolved `TARGET_HOME` without `eval`, fixed `apt-get update -y` flag, supported SysVinit `.xprofile` checks in `--status`, added `[ -t 0 ]`/`-y` uninstall guards, fixed `$\rightarrow$` typo, and added phonetic regression assertions to `test_suite.sh`.

---

## 4. LibreChat, Migration Tools & Local Forgejo

- **LibreChat & MeiliSearch** — [docker-compose.yml](../Setup-Libre-Chat/docker-compose.yml), [setup-librechat.sh](../Setup-Libre-Chat/setup-librechat.sh), [toggle-meilisearch.sh](../Setup-Libre-Chat/tools/toggle-meilisearch.sh)
  - Parameterized `ALLOW_REGISTRATION`, `SEARCH`, and `MEILI_MASTER_KEY` defaults in `docker-compose.yml`.
  - Made `--status` non-mutating, called `ensure_data_dir` in native install, moved native logs into `$DATA_DIR`, honored `$TARGET_HOME`, cleaned desktop/launcher symlinks on `--uninstall`, upgraded `MEILI_MASTER_KEY` to `openssl rand -hex 32`, stopped mutating the git-tracked template compose file, added timestamped backups, Docker Compose v1 fallback, and `curl -m 2` timeouts.
- **LibreChat Python Tools (`librechat_tools/`)** — [mongo_client.py](../Setup-Libre-Chat/tools/librechat_tools/storage/mongo_client.py), [html_to_md.py](../Setup-Libre-Chat/tools/librechat_tools/converters/html_to_md.py), [asset_linker.py](../Setup-Libre-Chat/tools/librechat_tools/media/asset_linker.py), [datetime_parser.py](../Setup-Libre-Chat/tools/librechat_tools/common/datetime_parser.py), [json_exporter.py](../Setup-Libre-Chat/tools/librechat_tools/storage/json_exporter.py), [chatgpt_images_cli.py](../Setup-Libre-Chat/tools/librechat_tools/cli/chatgpt_images_cli.py), [gemini_migrator_cli.py](../Setup-Libre-Chat/tools/librechat_tools/cli/gemini_migrator_cli.py)
  - Added native `mongosh` (`MONGO_URI`) fallback and batched `bulkWrite` updates with URI-hash deduplication instead of stem collisions.
  - Prevented inline SVG overwrites via content-hashed `diagram_<hash>.svg`, unwrapped `<a href><img/></a>` cleanly, stopped aggressive `split("-")` stem collisions in `asset_linker.py`, preserved fractional seconds `.` and `day == hour/minute` dates in `datetime_parser.py`, fixed UTC `"Z"` conversion in `to_claude_format()`, and added path/directory guards in CLI entrypoints.
- **Forgejo Localhost** — [forgejo-localhost.sh](../Setup-Local-GitHub/forgejo-localhost.sh), [Setup-Local-GitHub/docker-compose.yml](../Setup-Local-GitHub/docker-compose.yml)
  - Fixed `--enable-tls` startup by writing `CERT_FILE`/`KEY_FILE` into `app.ini` and honoring `https://` in health checks, status, credentials, and repo clone URLs; avoided `sed /` delimiter breakage on password reset via `awk`; handled missing optional `credentials.txt` in `backup`/`restore`; stopped disabling systemd autostart on `stop`/`restart`; added flag-order flexibility, `--yes`/`[ -t 0 ]` uninstall guard, `RUN_USER=${TARGET_USER}`, `cp -p` backups, and dynamic `USER_UID`/`USER_GID` in Compose.

---

## 5. LLAMA-CPP & System/Dev Modules

- **LLAMA-CPP (Modern & Legacy)** — [Setup-LLAMA-CPP/setup-LLAMA.CPP.sh](../Setup-LLAMA-CPP/setup-LLAMA.CPP.sh), [Setup-LLAMA-CPP-LEGACY/setup-LLAMA.CPP.sh](../Setup-LLAMA-CPP-LEGACY/setup-LLAMA.CPP.sh)
  - Upgraded to `set -euo pipefail`, initialized `NVIDIA_VRAM_MB="Unknown"` safely, cleared stale `CMakeCache.txt` when switching backends, RAM-capped parallel build threads (`TOTAL_RAM_MB / 1500`), downloaded `.gguf` files atomically via `.part` + `curl -fSL`, persisted chosen `$CURRENT_MODEL_FILE` for launchers (`~/.local/bin` symlinks + `llama-bin/.default_model`), and added `[ -t 0 ]`/`--yes`.
  - Updated legacy installer with `TARGET_HOME`, `--status`, architecture guard for x86-only flags, `/etc/fstab` backups, `.part` atomic download, removed dead `run-small-llm.sh` prompt, and avoided unsafe `ca-certificates`/`curl`/`git` removal on `--uninstall`.
- **Remaining Modules**
  - [Setup-Config-Sync/backup-dev-configs.sh](../Setup-Config-Sync/backup-dev-configs.sh): `set -euo pipefail`, `PKEXEC_UID` support, `[ -t 0 ]` guards, and `.bashrc` backup.
  - [Setup-Deep-Sleep/setup-deep-sleep.sh](../Setup-Deep-Sleep/setup-deep-sleep.sh): scoped whitespace cleanup exclusively to `GRUB_CMDLINE_LINUX_DEFAULT=` and backed up `/etc/default/grub` on revert.
  - [Setup-Detailed-Conkey/Setup-Detailed-Conky.sh](../Setup-Detailed-Conkey/Setup-Detailed-Conky.sh): removed invalid `-y` from `apt-get update`.
  - [Setup-GDrive/setup-GoogleDrive.sh](../Setup-GDrive/setup-GoogleDrive.sh): added `PKEXEC_UID` & primary-group `chown`, `[ -t 0 ]` guards, and `.bashrc` backup.
  - [Setup-Tmux/setup-tmux.sh](../Setup-Tmux/setup-tmux.sh): `set -euo pipefail`, `PKEXEC_UID`, removed `apt update -y`, used `command -v tmux`, and backed up `.bashrc`.
  - [Setup-Sync-Time/sync-time.sh](../Setup-Sync-Time/sync-time.sh): added `[ -t 0 ]` check in `set_manual_time_interactive()`.
  - [Setup-Virtual-Box/setup_virtualbox_secure.sh](../Setup-Virtual-Box/setup_virtualbox_secure.sh): guarded required CLI flag values under `set -u` and added `PKEXEC_UID` fallback.

---

## 6. Post-Edit Verification Results

All checks below ran after the final code edit and passed with zero failures:

| Check / Suite | Scope | Result |
| :--- | :--- | :--- |
| `bash -n` | All 24 `.sh` scripts | **24 / 24 passed** |
| `.venv/bin/python -m py_compile` | All 33 `.py` files | **33 / 33 passed** |
| `node --check` | All 3 `.js` files (`Setup-Hinglish`) | **3 / 3 passed** |
| [Setup-Hinglish/test_suite.sh](../Setup-Hinglish/test_suite.sh) | Transliteration, CDN audit, CLI, DOM | **25 / 25 passed** |
| [Setup-Virtual-Box/test_suite.sh](../Setup-Virtual-Box/test_suite.sh) | Dry-runs, SHA256 verification, uninstall | **8 / 8 passed** |
| [Setup-Brightness/setup-brightness.sh](../Setup-Brightness/setup-brightness.sh) `--test` | AST, network audit, regex, warmth, CLI | **6 / 6 passed** |
| `./doctor.sh` | Master environment & module audit | **Exit 0** |
| Module `--help` / `--status` | 20 `--help` & 16 rootless `--status` scripts + `setup-manager.py --help/--version` | **All passed** |
| Python unit checks | `datetime_parser`, `json_exporter`, `html_to_md`, `ANSIColorConverter`, `server.py` | **All passed** |
