# Setup-Drawing — Lightweight Canvas Drawing & PDF Annotation

`Setup-Drawing` installs two fast, native, zero-telemetry open-source applications from official Debian repositories for raster image editing, quick architecture/UI sketches, whiteboard drawing, and PDF annotation.

---

## Included Tools

| Tool | Toolkit | Purpose | Active RAM | Idle RAM | Upstream Repository |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **KolourPaint** | C++ / Qt | MS Paint-style raster pixel editor (crop, resize, arrows, text, screenshot markup) | ~20–40 MB | 0 MB | [KDE/kolourpaint](https://github.com/KDE/kolourpaint) |
| **Xournal++** | C++ / GTK3 | Pressure-sensitive drawing, infinite whiteboard canvases, and PDF annotation/signing | ~30–50 MB | 0 MB | [xournalpp/xournalpp](https://github.com/xournalpp/xournalpp) |

---

## Folder Structure

```text
Setup-Drawing/
├── setup-drawing.sh    # Installer, status checker, and uninstaller (APT native packages)
└── README.md           # Documentation & command reference
```

---

## Command Reference

### Install Both Tools (Recommended)
```bash
sudo ./Setup-Drawing/setup-drawing.sh --install
```

### Install Individually
```bash
sudo ./Setup-Drawing/setup-drawing.sh --kolourpaint   # Raster image editor only
sudo ./Setup-Drawing/setup-drawing.sh --xournalpp     # Whiteboard & PDF annotator only
```

### Non-Interactive Install (`-y`)
```bash
sudo ./Setup-Drawing/setup-drawing.sh --install --yes
```

### Check Status (Rootless)
```bash
./Setup-Drawing/setup-drawing.sh --status
```

### Uninstall
```bash
sudo ./Setup-Drawing/setup-drawing.sh --uninstall
```

---

## Everyday Usage & Shortcuts

- **Quick pixel edits / UI arrows**:
  ```bash
  kolourpaint screenshot.png &
  ```
- **Annotate PDFs or open a scratch whiteboard**:
  ```bash
  xournalpp document.pdf &
  ```
- Both tools integrate directly into your desktop application menu under **Graphics** / **Office**.
- **Zero Background Overhead**: Neither application registers any background daemon, tray service, or autostart entry.

---

## Privacy & Upstream Attribution

- **100% Offline & Zero Telemetry**: Both `kolourpaint` and `xournalpp` run strictly locally with no cloud sync or analytics beacons.
- **Debian Dev Suite** acts solely as an orchestration and health-check wrapper around the upstream APT packages:
  - **KolourPaint** — © KDE Community ([github.com/KDE/kolourpaint](https://github.com/KDE/kolourpaint)), GPL-2.0+ / LGPL-2.0+.
  - **Xournal++** — © Xournal++ Developers ([github.com/xournalpp/xournalpp](https://github.com/xournalpp/xournalpp)), GPL-2.0.
