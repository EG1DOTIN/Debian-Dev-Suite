# Setup-Secrets — Offline Password Vault & SSH Key Integration

Part of **Debian Dev Suite** (100% FOSS, zero telemetry, Qt-native).

Installs **KeePassXC** for encrypted local `.kdbx` credential management and built-in SSH-agent integration alongside [Setup-Local-GitHub](../Setup-Local-GitHub/README.md) (`127.0.0.1:2222`).

## Upstream Component & License

| Component | Upstream Repository | License | Role |
| :--- | :--- | :--- | :--- |
| **KeePassXC** | [github.com/keepassxreboot/keepassxc](https://github.com/keepassxreboot/keepassxc) | GPL-2.0 / GPL-3.0 | Offline Qt password vault & SSH-key agent |

## Usage

```bash
cd Setup-Secrets
chmod +x setup-secrets.sh

./setup-secrets.sh --install          # Install KeePassXC & harden ~/Documents/Vaults and ~/.ssh
./setup-secrets.sh --status           # Rootless vault & SSH key audit
./setup-secrets.sh --autostart on     # Enable launch on desktop login (off for manual)
./setup-secrets.sh --uninstall        # Remove autostart hook (keeps all .kdbx vaults & SSH keys)
```
