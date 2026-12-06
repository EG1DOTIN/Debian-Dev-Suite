# Setup-LowRAM-Boost — `earlyoom` + `zram` Memory Protection

Part of **Debian Dev Suite** (100% FOSS, zero telemetry, systemd & SysVinit compatible).

Prevents desktop lockups on 2 GB–8 GB laptops when compiling software, running Docker containers, or loading local LLMs via `llama.cpp`.

## Upstream Components & Licenses

| Component | Upstream Repository | License | Role |
| :--- | :--- | :--- | :--- |
| **earlyoom** | [github.com/rfjakob/earlyoom](https://github.com/rfjakob/earlyoom) | MIT License | ~1–2 MB C daemon that frees memory before the kernel OOM freezes the desktop |
| **zram-tools** | Debian `zram-tools` (Linux kernel `zram`) | GPL-2.0 | Creates compressed in-memory swap (LZ4, 50% of RAM) with zero disk wear |

## Usage

```bash
cd Setup-LowRAM-Boost
chmod +x setup-lowram-boost.sh

sudo ./setup-lowram-boost.sh --install          # Install & start earlyoom + zramswap
./setup-lowram-boost.sh --status                # Rootless live RAM/zram audit
sudo ./setup-lowram-boost.sh --autostart off    # Switch to manual start only
sudo ./setup-lowram-boost.sh --uninstall        # Stop, disable, and optionally remove packages
```
