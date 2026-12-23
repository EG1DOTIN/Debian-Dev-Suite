#!/usr/bin/env bash
# ==============================================================================
# Setup-Firewall-Sandbox — UFW / GUFW Firewall + Firejail App Sandbox
# Part of the Debian Dev Suite (100% FOSS, Zero Telemetry)
#
# Configures a default-deny incoming host firewall (preserving 127.0.0.1 loopback)
# and installs Firejail for lightweight browser/app sandboxing.
# Dual Init Compatible: systemd & SysVinit / MX Linux / antiX
#
# USAGE:
#   sudo ./setup-firewall-sandbox.sh --install
#   ./setup-firewall-sandbox.sh --status
#   ./setup-firewall-sandbox.sh --autostart [on|off|status]
#   sudo ./setup-firewall-sandbox.sh --uninstall
# ==============================================================================

set -euo pipefail

BOLD="\033[1m"
GREEN="\033[0;32m"
CYAN="\033[0;36m"
YELLOW="\033[1;33m"
RED="\033[0;31m"
RESET="\033[0m"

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

is_systemd() {
    [ -d /run/systemd/system ] && command -v systemctl >/dev/null 2>&1
}

require_root() {
    if [ "${EUID:-$(id -u)}" -ne 0 ]; then
        print_fail "Root privileges required to install or modify firewall/sandbox rules."
        echo "Please run: sudo $0 $*"
        exit 1
    fi
}

show_help() {
    cat << 'EOF'
Usage: ./setup-firewall-sandbox.sh [OPTION]

Installs and configures UFW (Uncomplicated Firewall), optional GUFW GUI,
and Firejail kernel namespace sandboxing while preserving 127.0.0.1 loopback apps.

Options:
  --install, -i          Install ufw, gufw (if desktop/available), and firejail
  --status, -s           Show UFW rules and Firejail availability (rootless)
  --autostart [on|off]   Enable or disable firewall activation on boot
  --uninstall, -u        Disable firewall and optionally remove packages
  -y, --yes              Non-interactive mode
  --help, -h             Show this help message
EOF
}

do_install() {
    require_root "--install"
    print_header "Installing Host Firewall (UFW/GUFW) & Firejail Sandbox"

    export DEBIAN_FRONTEND=noninteractive
    apt-get update
    local pkgs=(ufw firejail)
    if apt-cache policy gufw 2>/dev/null | grep -qE 'Candidate:\s*[^ (]'; then
        pkgs+=(gufw)
    fi
    apt-get install -y "${pkgs[@]}"

    print_info "Applying hardened localhost-safe UFW rules (deny incoming, allow outgoing)..."
    ufw default deny incoming
    ufw default allow outgoing
    ufw allow in on lo >/dev/null 2>&1 || true

    # Guard against locking out active SSH sessions on remote/headless systems
    if [ -n "${SSH_CONNECTION:-}" ] || [ -n "${SSH_TTY:-}" ]; then
        print_warn "Active SSH session detected!"
        local allow_ssh="y"
        if [ -t 0 ]; then
            read -r -p "Allow incoming SSH (OpenSSH / port 22) to prevent lockout? [Y/n]: " allow_ssh || allow_ssh="y"
            allow_ssh="${allow_ssh:-y}"
        fi
        if [[ "$allow_ssh" =~ ^[Yy] ]]; then
            ufw allow OpenSSH >/dev/null 2>&1 || ufw allow 22/tcp >/dev/null 2>&1 || true
            print_pass "Added incoming SSH allow rule to prevent remote lockout."
        fi
    fi

    ufw --force enable

    if is_systemd; then
        systemctl enable ufw >/dev/null 2>&1 || true
    elif command -v update-rc.d >/dev/null 2>&1 && [ -x /etc/init.d/ufw ]; then
        update-rc.d ufw defaults >/dev/null 2>&1 || true
        service ufw start >/dev/null 2>&1 || true
    fi

    print_pass "UFW active (incoming blocked, outgoing & 127.0.0.1 loopback allowed)."
    if command -v firejail >/dev/null 2>&1; then
        print_pass "Firejail installed: run sandboxed apps with 'firejail <app>' (e.g. firejail firefox)"
    fi
    echo
    do_status
}

manage_autostart() {
    local action="${1:-status}"
    case "$action" in
        enable|on|auto|--enable|--on|yes)
            require_root "--autostart on"
            command -v ufw >/dev/null 2>&1 && ufw --force enable >/dev/null 2>&1 || true
            if is_systemd; then
                systemctl enable ufw >/dev/null 2>&1 || true
            elif command -v update-rc.d >/dev/null 2>&1 && [ -x /etc/init.d/ufw ]; then
                update-rc.d ufw defaults >/dev/null 2>&1 || true
            fi
            print_pass "UFW boot autostart ENABLED."
            ;;
        disable|off|on-demand|manual|--disable|--off|no)
            require_root "--autostart off"
            command -v ufw >/dev/null 2>&1 && ufw disable >/dev/null 2>&1 || true
            if is_systemd; then
                systemctl disable ufw >/dev/null 2>&1 || true
            elif command -v update-rc.d >/dev/null 2>&1; then
                update-rc.d ufw remove >/dev/null 2>&1 || true
            fi
            print_info "UFW set to MANUAL mode (boot autostart disabled)."
            ;;
        status|--status)
            if [ -f /etc/ufw/ufw.conf ] && grep -q '^ENABLED=yes' /etc/ufw/ufw.conf 2>/dev/null; then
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
    print_header "Firewall & Sandbox Diagnostic Status"

    if command -v ufw >/dev/null 2>&1; then
        if [ "${EUID:-$(id -u)}" -eq 0 ]; then
            ufw status verbose || true
        else
            if [ -f /etc/ufw/ufw.conf ] && grep -q '^ENABLED=yes' /etc/ufw/ufw.conf 2>/dev/null; then
                print_pass "UFW Firewall    : ENABLED at boot (/etc/ufw/ufw.conf)"
            else
                print_warn "UFW Firewall    : Installed, currently DISABLED"
            fi
            print_info "Run 'sudo ufw status verbose' for detailed active rule table."
        fi
    else
        print_info "UFW Firewall    : Not installed"
    fi

    if command -v gufw >/dev/null 2>&1; then
        print_pass "GUFW GUI        : Installed"
    fi

    if command -v firejail >/dev/null 2>&1; then
        local fj_ver
        fj_ver=$(firejail --version 2>/dev/null | head -n1 || echo "installed")
        print_pass "Firejail Sandbox: $fj_ver"
    else
        print_info "Firejail Sandbox: Not installed"
    fi
    echo
}

do_uninstall() {
    require_root "--uninstall"
    print_header "Uninstalling Firewall & Sandbox"

    if command -v ufw >/dev/null 2>&1; then
        ufw disable >/dev/null 2>&1 || true
        print_pass "Disabled UFW firewall rules."
    fi

    local remove_pkgs="n"
    if [ "$AUTO_YES" -eq 1 ]; then
        remove_pkgs="y"
    elif [ -t 0 ]; then
        read -r -p "Remove ufw, gufw, and firejail APT packages? [y/N]: " remove_pkgs || remove_pkgs="n"
    fi

    if [[ "$remove_pkgs" =~ ^[Yy]$ ]]; then
        for pkg in ufw gufw firejail; do
            dpkg -s "$pkg" >/dev/null 2>&1 && apt-get remove -y "$pkg" || true
        done
        apt-get autoremove -y || true
        print_pass "Removed firewall & sandbox packages."
    else
        print_info "Preserved packages (UFW disabled)."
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
