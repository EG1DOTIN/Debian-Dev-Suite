#!/usr/bin/env bash
# ==============================================================================
# Setup-Secrets — KeePassXC Offline Vault & SSH Key Helper
# Part of the Debian Dev Suite (100% FOSS, Zero Telemetry)
#
# Installs KeePassXC (Qt password vault + built-in SSH agent) and ensures
# hardened ~/.ssh permissions (0700) with optional desktop autostart toggle.
# Dual Init Compatible: systemd & SysVinit / MX Linux / antiX
#
# USAGE:
#   ./setup-secrets.sh --install
#   ./setup-secrets.sh --status
#   ./setup-secrets.sh --autostart [on|off|status]
#   ./setup-secrets.sh --uninstall
# ==============================================================================

set -euo pipefail

BOLD="\033[1m"
GREEN="\033[0;32m"
CYAN="\033[0;36m"
YELLOW="\033[1;33m"
RED="\033[0;31m"
RESET="\033[0m"

TARGET_USER="${SUDO_USER:-}"
if [ -z "$TARGET_USER" ] && [ -n "${PKEXEC_UID:-}" ]; then
    TARGET_USER="$(getent passwd "$PKEXEC_UID" 2>/dev/null | cut -d: -f1 || true)"
fi
TARGET_USER="${TARGET_USER:-${USER:-$(id -un)}}"
TARGET_GROUP="$(id -gn "$TARGET_USER" 2>/dev/null || echo "$TARGET_USER")"
TARGET_HOME="$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || echo "${HOME:-/home/$TARGET_USER}")"

VAULT_DIR="$TARGET_HOME/Documents/Vaults"
SSH_DIR="$TARGET_HOME/.ssh"
AUTOSTART_DIR="$TARGET_HOME/.config/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/keepassxc.desktop"
AUTO_YES=0

print_header() {
    echo -e "\n${BOLD}${CYAN}==================================================================${RESET}"
    echo -e "${BOLD}${CYAN}  $1${RESET}"
    echo -e "${BOLD}${CYAN}==================================================================${RESET}\n"
}

print_pass() { echo -e "  [${GREEN}✔${RESET}] $1"; }
print_warn() { echo -e "  [${YELLOW}⚠${RESET}] ${YELLOW}$1${RESET}"; }
print_fail() { echo -e "  [${RED}✖${RESET}] ${RED}$1${RESET}"; }
print_info() { echo -e "  [${CYAN}ℹ${RESET}] ${CYAN}$1${RESET}"; }

show_help() {
    cat << 'EOF'
Usage: ./setup-secrets.sh [OPTION]

Installs KeePassXC (offline encrypted Qt password manager & SSH-agent integration)
and hardens ~/.ssh permissions for local Git Forge / GitHub workflows.

Options:
  --install, -i          Install KeePassXC and configure vault/SSH directories
  --status, -s           Show KeePassXC, SSH key, and autostart status (rootless)
  --autostart [on|off]   Enable or disable KeePassXC login autostart
  --uninstall, -u        Remove autostart hook and optionally uninstall KeePassXC
  -y, --yes              Non-interactive mode
  --help, -h             Show this help message
EOF
}

do_install() {
    print_header "Installing Offline Secrets Vault (KeePassXC)"

    if ! command -v keepassxc >/dev/null 2>&1; then
        print_info "Installing keepassxc via APT..."
        if [ "${EUID:-$(id -u)}" -eq 0 ]; then
            apt-get update && apt-get install -y keepassxc
        else
            sudo apt-get update && sudo apt-get install -y keepassxc
        fi
    else
        print_pass "KeePassXC already installed."
    fi

    mkdir -p "$VAULT_DIR" "$SSH_DIR"
    chmod 700 "$VAULT_DIR" "$SSH_DIR"
    if [ "${EUID:-$(id -u)}" -eq 0 ]; then
        chown -R "$TARGET_USER:$TARGET_GROUP" "$VAULT_DIR" "$SSH_DIR" 2>/dev/null || true
    fi
    print_pass "Prepared private vault folder ($VAULT_DIR, mode 0700) and SSH dir ($SSH_DIR, mode 0700)"

    if [ ! -f "$SSH_DIR/id_ed25519" ]; then
        local gen_key="n"
        if [ -t 0 ] && [ "$AUTO_YES" -eq 0 ]; then
            read -r -p "Generate a new Ed25519 SSH key for Forgejo/Git? [y/N]: " gen_key || gen_key="n"
        fi
        if [[ "$gen_key" =~ ^[Yy]$ ]]; then
            local key_cmd=(ssh-keygen -t ed25519 -C "${TARGET_USER}@localhost" -f "$SSH_DIR/id_ed25519")
            if [ "${EUID:-$(id -u)}" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
                if command -v runuser >/dev/null 2>&1; then
                    runuser -u "$TARGET_USER" -- "${key_cmd[@]}"
                else
                    sudo -u "$TARGET_USER" -- "${key_cmd[@]}"
                fi
            else
                "${key_cmd[@]}"
            fi
        fi
    else
        print_pass "Existing SSH key detected: $SSH_DIR/id_ed25519"
    fi

    # Keep KeePassXC manual by default unless user enables it in Settings or via --autostart on
    manage_autostart off >/dev/null 2>&1 || true

    echo
    print_info "Tip: Open KeePassXC -> Tools -> Settings -> SSH Agent -> Enable SSH Agent Integration."
    print_info "Enable/disable login launch anytime via GUI Manager Settings or: ./setup-secrets.sh --autostart on"
}

manage_autostart() {
    local action="${1:-status}"
    case "$action" in
        enable|on|auto|--enable|--on|yes)
            mkdir -p "$AUTOSTART_DIR"
            cat > "$AUTOSTART_FILE" << 'EOF'
[Desktop Entry]
Type=Application
Name=KeePassXC Vault
Comment=Offline password and SSH key manager
Exec=keepassxc
Icon=keepassxc
Terminal=false
Hidden=false
X-GNOME-Autostart-enabled=true
EOF
            chmod 644 "$AUTOSTART_FILE"
            if [ "${EUID:-$(id -u)}" -eq 0 ]; then
                chown "$TARGET_USER:$TARGET_GROUP" "$AUTOSTART_FILE" 2>/dev/null || true
            fi
            print_pass "KeePassXC autostart ENABLED ($AUTOSTART_FILE)."
            ;;
        disable|off|on-demand|manual|--disable|--off|no)
            mkdir -p "$AUTOSTART_DIR"
            cat > "$AUTOSTART_FILE" << 'EOF'
[Desktop Entry]
Type=Application
Name=KeePassXC Vault
Comment=Offline password and SSH key manager
Exec=keepassxc
Icon=keepassxc
Terminal=false
Hidden=true
X-GNOME-Autostart-enabled=false
EOF
            chmod 644 "$AUTOSTART_FILE"
            if [ "${EUID:-$(id -u)}" -eq 0 ]; then
                chown "$TARGET_USER:$TARGET_GROUP" "$AUTOSTART_FILE" 2>/dev/null || true
            fi
            print_info "KeePassXC set to MANUAL start only ($AUTOSTART_FILE Hidden=true)."
            ;;
        status|--status)
            if [ -f "$AUTOSTART_FILE" ] && ! grep -q '^Hidden=true' "$AUTOSTART_FILE" 2>/dev/null; then
                echo "ENABLED"
            else
                echo "MANUAL"
            fi
            ;;
        *)
            print_fail "Unknown autostart action: '$action'"
            exit 1
            ;;
    esac
}

do_status() {
    print_header "Secrets Vault & SSH Status (KeePassXC)"

    if command -v keepassxc >/dev/null 2>&1; then
        local ver
        ver=$(keepassxc --version 2>/dev/null | head -n1 || echo "installed")
        print_pass "KeePassXC       : Installed ($ver)"
    else
        print_info "KeePassXC       : Not installed"
    fi

    if [ -d "$SSH_DIR" ]; then
        local keys
        keys=$(find "$SSH_DIR" -maxdepth 1 -type f -name '*.pub' 2>/dev/null | wc -l)
        print_pass "SSH Directory   : $SSH_DIR ($keys public key(s) present)"
    else
        print_info "SSH Directory   : Not created yet"
    fi

    if [ -d "$VAULT_DIR" ]; then
        local vaults
        vaults=$(find "$VAULT_DIR" -maxdepth 2 -type f -name '*.kdbx' 2>/dev/null | wc -l)
        print_pass "Vaults Folder   : $VAULT_DIR ($vaults .kdbx database(s))"
    fi

    echo "  - Autostart Mode: $(manage_autostart status)"
    echo
}

do_uninstall() {
    print_header "Uninstalling Secrets Setup"
    rm -f "$AUTOSTART_FILE"
    print_pass "Removed autostart entry (preserved $VAULT_DIR and $SSH_DIR safely)."

    local remove_pkg="n"
    if [ "$AUTO_YES" -eq 1 ]; then
        remove_pkg="y"
    elif [ -t 0 ]; then
        read -r -p "Uninstall keepassxc APT package (your .kdbx databases are kept)? [y/N]: " remove_pkg || remove_pkg="n"
    fi

    if [[ "$remove_pkg" =~ ^[Yy]$ ]]; then
        if dpkg -s keepassxc >/dev/null 2>&1; then
            if [ "${EUID:-$(id -u)}" -eq 0 ]; then
                apt-get remove -y keepassxc && apt-get autoremove -y || true
            else
                sudo apt-get remove -y keepassxc && sudo apt-get autoremove -y || true
            fi
            print_pass "Removed keepassxc package."
        fi
    fi
}

ACTION=""
AUTOSTART_ARG="status"
while [ $# -gt 0 ]; do
    case "$1" in
        --yes|-y) AUTO_YES=1; shift ;;
        --install|-i) ACTION="install"; shift ;;
        --status|-s) ACTION="status"; shift ;;
        --uninstall|-u) ACTION="uninstall"; shift ;;
        --autostart|autostart)
            ACTION="autostart"
            if [ $# -gt 1 ] && [[ "${2:0:1}" != "-" ]]; then
                AUTOSTART_ARG="$2"; shift 2
            else
                shift
            fi
            ;;
        --help|-h) show_help; exit 0 ;;
        *)
            print_fail "Unknown option: $1"
            show_help
            exit 1
            ;;
    esac
done

case "$ACTION" in
    install) do_install ;;
    status) do_status ;;
    uninstall) do_uninstall ;;
    autostart) manage_autostart "$AUTOSTART_ARG" ;;
    "") show_help; exit 0 ;;
esac
