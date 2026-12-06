# Setup-Capture — Flameshot Screenshots & SimpleScreenRecorder

Part of **Debian Dev Suite** (100% FOSS, zero telemetry, Qt-native).

Provides fast offline screenshot capture & annotation (**Flameshot**) and low-RAM X11 screen recording (**SimpleScreenRecorder**) for issue screenshots, bug repros, and documentation.

## Upstream Components & Licenses

| Component | Upstream Repository | License | Role |
| :--- | :--- | :--- | :--- |
| **Flameshot** | [github.com/flameshot-org/flameshot](https://github.com/flameshot-org/flameshot) | GPL-3.0 | Qt screenshot capture with arrows, blur & text markup |
| **SimpleScreenRecorder** | [github.com/MaartenBaert/ssr](https://github.com/MaartenBaert/ssr) | GPL-3.0 | Low-overhead Qt/C++ X11 screen recorder *(X11 sessions)* |

## Usage

```bash
cd Setup-Capture
chmod +x setup-capture.sh

./setup-capture.sh --install          # Install Flameshot & SimpleScreenRecorder
./setup-capture.sh --status           # Rootless status & autostart check
./setup-capture.sh --autostart off    # Switch Flameshot tray to manual launch only
./setup-capture.sh --uninstall        # Remove autostart entry and optionally uninstall packages
```
