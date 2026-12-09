# Setup-Notes — Local-First & E2EE Markdown Notes (Joplin)

`Setup-Notes` orchestrates **Joplin**, an open-source Markdown note-taking and to-do knowledge base with optional end-to-end encryption (E2EE), designed to run strictly locally with zero telemetry.

---

## Deployment Modes (Lightweight vs. Full Desktop)

| Mode | Flag | Resource Footprint | How It Installs |
| :--- | :--- | :--- | :--- |
| **Joplin CLI / TUI** *(Default)* | `--cli` | ~40–60 MB active RAM, 0 MB idle | Rootless isolated `npm` prefix in `~/.local/share/dev-setups/joplin-cli` -> `~/.local/bin/joplin` |
| **Joplin Desktop** *(Optional)* | `--desktop` | ~180–250 MB active RAM (Electron) | Official [laurent22/joplin](https://github.com/laurent22/joplin) `.AppImage` verified via `.sha512` / SHA256 -> `~/.local/share/dev-setups/joplin-desktop/Joplin.AppImage` |
| **Both CLI & Desktop** | `--all` | Both modes available | Installs CLI + verified Desktop AppImage + app launcher |

---

## Folder Structure

```text
Setup-Notes/
├── setup-notes.sh      # Rootless installer, SHA512 verifier, privacy hardener, autostart manager
└── README.md           # Documentation & command reference
```

---

## Command Reference

### Install Joplin CLI (Rootless, Minimal RAM)
```bash
./Setup-Notes/setup-notes.sh --cli
```
*(Requires Node.js / `npm`, automatically detected from system PATH or `Setup-Dev-Tools` `fnm` installation.)*

### Install Official Joplin Desktop (SHA512 Verified)
```bash
./Setup-Notes/setup-notes.sh --desktop
```

### Install Both CLI & Desktop
```bash
./Setup-Notes/setup-notes.sh --all
```

### Check Status, Privacy Settings & Autostart (Rootless)
```bash
./Setup-Notes/setup-notes.sh --status
```

### Manage Desktop Login Autostart
```bash
./Setup-Notes/setup-notes.sh --autostart on      # Start Joplin Desktop automatically at login
./Setup-Notes/setup-notes.sh --autostart off     # Keep Manual (default)
./Setup-Notes/setup-notes.sh --autostart status  # Prints ENABLED or MANUAL
```

### Uninstall Binaries (Notes Database Preserved)
```bash
./Setup-Notes/setup-notes.sh --uninstall
```
> [!NOTE]
> Uninstalling removes binaries, `.desktop` launchers, and autostart entries while leaving your notes database in `~/.config/joplin` and `~/.config/joplin-desktop` completely intact.

---

## Privacy & Zero-Telemetry Hardening

During installation, `setup-notes.sh` automatically updates `~/.config/joplin/settings.json` and `~/.config/joplin-desktop/settings.json` (backing up any existing file first) with privacy-first defaults:
- `"autoUpdateEnabled": false` — prevents background GitHub release polling.
- `"trackLocation": false` — stops GPS/location coordinates from being attached to notes.
- `"clipperServer.autoStart": false` — avoids opening local web-clipper sockets unless explicitly enabled.
- `"sync.target": 0` — keeps all notes 100% local by default until you configure local directory, Syncthing, Nextcloud, or WebDAV sync.

---

## Upstream Attribution

- **Joplin** — © Laurent Cozic and Contributors ([github.com/laurent22/joplin](https://github.com/laurent22/joplin)), MIT License.
- **Debian Dev Suite** acts strictly as an installation, verification, privacy configuration, and desktop integration wrapper.
