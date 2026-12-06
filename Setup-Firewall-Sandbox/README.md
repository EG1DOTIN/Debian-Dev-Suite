# Setup-Firewall-Sandbox — UFW Firewall & Firejail App Sandbox

Part of **Debian Dev Suite** (100% FOSS, zero telemetry, systemd & SysVinit compatible).

Protects your workstation with a default-deny incoming host firewall (`ufw` + optional `gufw`) while keeping `127.0.0.1` loopback developer servers untouched, plus lightweight namespace sandboxing (`firejail`) for untrusted apps and web browsers.

## Upstream Components & Licenses

| Component | Upstream / Origin | License | Role |
| :--- | :--- | :--- | :--- |
| **UFW** | Canonical / Debian `ufw` | GPL-3.0 | Host firewall configured to block unsolicited incoming LAN/WAN connections |
| **GUFW** | [github.com/costales/gufw](https://github.com/costales/gufw) | GPL-3.0 | Optional graphical frontend for UFW rules |
| **Firejail** | [github.com/netblue30/firejail](https://github.com/netblue30/firejail) | GPL-2.0 | Linux namespaces & seccomp-bpf sandbox (`firejail firefox`) |

## Usage

```bash
cd Setup-Firewall-Sandbox
chmod +x setup-firewall-sandbox.sh

sudo ./setup-firewall-sandbox.sh --install       # Install & enable UFW + Firejail
./setup-firewall-sandbox.sh --status             # Rootless status check
sudo ./setup-firewall-sandbox.sh --autostart off # Disable boot firewall activation
sudo ./setup-firewall-sandbox.sh --uninstall     # Disable firewall and optionally remove packages
```
