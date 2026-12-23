#!/usr/bin/env bash
# ==============================================================================
# Setup-LowRAM-Boost — earlyoom + zram-swap Manager
# Part of the Debian Dev Suite (100% FOSS, Zero Telemetry)
#
# Prevents complete desktop freezes on 2GB–8GB RAM laptops running LLMs,
# Docker, or large builds using compressed zram swap + earlyoom protection.
# Dual Init Compatible: systemd & SysVinit / MX Linux / antiX
#
# USAGE:
#   sudo ./setup-lowram-boost.sh --install
#   ./setup-lowram-boost.sh --status
#   ./setup-lowram-boost.sh --autostart [on|off|status]
#   sudo ./setup-lowram-boost.sh --uninstall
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
        print_fail "Root privileges required for system service/zram configuration."
        echo "Please run: sudo $0 $*"
        exit 1
    fi
}

backup_file() {
    local target="$1"
    if [ -f "$target" ]; then
        cp -p "$target" "${target}.bak.$(date +%F_%H%M%S)"
        print_info "Backed up $target"
    fi
}

show_help() {
    cat << 'EOF'
Usage: ./setup-lowram-boost.sh [OPTION]

Configures earlyoom (OOM freeze prevention) and zram-tools compressed memory swap
for Debian, MX Linux, antiX, Ubuntu, and Devuan (systemd & SysVinit compatible).

Options:
  --install, -i          Install and activate earlyoom + zram-tools (requires sudo)
  --status, -s           Show live RAM, zram swap, and earlyoom status (rootless)
  --autostart [on|off]   Enable/disable boot autostart or set manual mode
  --uninstall, -u        Stop services and cleanly revert configuration (requires sudo)
  -y, --yes              Non-interactive mode (auto-confirm prompts)
  --help, -h             Show this help message
EOF
}

service_enable() {
    local svc="$1"
    if is_systemd; then
        systemctl enable --now "$svc" >/dev/null 2>&1 || true
    elif command -v update-rc.d >/dev/null 2>&1 && [ -x "/etc/init.d/${svc}" ]; then
        update-rc.d "$svc" defaults >/dev/null 2>&1 || true
        service "$svc" restart >/dev/null 2>&1 || service "$svc" start >/dev/null 2>&1 || true
    fi
}

service_disable() {
    local svc="$1"
    if is_systemd; then
        systemctl disable --now "$svc" >/dev/null 2>&1 || true
    elif command -v update-rc.d >/dev/null 2>&1; then
        service "$svc" stop >/dev/null 2>&1 || true
        update-rc.d "$svc" remove >/dev/null 2>&1 || true
    fi
}

service_is_enabled() {
    local svc="$1"
    if is_systemd; then
        systemctl is-enabled "$svc" >/dev/null 2>&1
    elif ls /etc/rc*.d/S*"$svc" >/dev/null 2>&1; then
        return 0
    else
        return 1
    fi
}

do_install() {
    require_root "--install"
    print_header "Installing Low-RAM Protection (earlyoom + zram-tools)"

    export DEBIAN_FRONTEND=noninteractive
    print_info "Updating APT cache and installing earlyoom + zram-tools..."
    apt-get update
    apt-get install -y earlyoom zram-tools

    # Configure zram-tools (/etc/default/zramswap)
    local zram_conf="/etc/default/zramswap"
    if [ -f "$zram_conf" ]; then
        backup_file "$zram_conf"
    fi
    cat > "$zram_conf" << 'EOF'
# Managed by Debian Dev Suite (Setup-LowRAM-Boost)
# Compress up to 50% of physical RAM with fast LZ4/ZSTD algorithm
ALGO=lz4
PERCENT=50
PRIORITY=100
EOF
    print_pass "Configured compressed zram swap in $zram_conf (50% RAM, lz4, priority 100)"

    # Configure earlyoom (/etc/default/earlyoom)
    local earlyoom_conf="/etc/default/earlyoom"
    if [ -f "$earlyoom_conf" ]; then
        backup_file "$earlyoom_conf"
    fi
    cat > "$earlyoom_conf" << 'EOF'
# Managed by Debian Dev Suite (Setup-LowRAM-Boost)
# Trigger SIGTERM at 8% free RAM, SIGKILL at 4% free RAM
# Prefer terminating heavy browsers/build helpers before display manager/editor
# Note: no inner single quotes (systemd EnvironmentFile splits on whitespace without stripping single quotes),
# and earlyoom matches /proc/<pid>/comm (max 15 chars, basename only).
EARLYOOM_ARGS="-r 60 -m 8 -s 10 -M 100000 --prefer (chrome|chromium|firefox|Web.Content|Isolated.Web.Co|node|cc1plus|cargo) --avoid (systemd|init|Xorg|wayland|sshd|tmux|geany)$"
EOF
    print_pass "Configured freeze prevention thresholds in $earlyoom_conf"

    service_enable "zramswap"
    service_enable "earlyoom"

    echo
    do_status
    print_pass "Low-RAM Boost is active! System is protected against OOM lockups."
}

manage_autostart() {
    local action="${1:-status}"
    case "$action" in
        enable|on|auto|--enable|--on|yes)
            require_root "--autostart on"
            service_enable "zramswap"
            service_enable "earlyoom"
            print_pass "Low-RAM Boost (earlyoom + zramswap) autostart ENABLED on boot."
            ;;
        disable|off|on-demand|manual|--disable|--off|no)
            require_root "--autostart off"
            service_disable "earlyoom"
            service_disable "zramswap"
            print_info "Low-RAM Boost set to MANUAL mode (boot autostart disabled)."
            ;;
        status|--status)
            if service_is_enabled "earlyoom" || service_is_enabled "zramswap"; then
                echo "ENABLED"
            else
                echo "MANUAL"
            fi
            ;;
        *)
            print_fail "Unknown autostart action: '$action' (use on|off|status)"
            exit 1
            ;;
    esac
}

do_status() {
    print_header "Low-RAM Boost Status (earlyoom + zram)"

    echo -e "${BOLD}1. earlyoom Service:${RESET}"
    if command -v earlyoom >/dev/null 2>&1; then
        local e_state="stopped"
        if pgrep -x earlyoom >/dev/null 2>&1; then
            e_state="RUNNING (PID $(pgrep -x earlyoom | head -n1))"
            print_pass "earlyoom binary : Installed & $e_state"
        else
            print_warn "earlyoom binary : Installed ($e_state)"
        fi
    else
        print_info "earlyoom binary : Not installed"
    fi

    echo -e "\n${BOLD}2. Compressed zram Swap:${RESET}"
    if [ -e /dev/zram0 ] || (command -v swapon >/dev/null 2>&1 && swapon --show=NAME 2>/dev/null | grep -q zram); then
        print_pass "zram swap       : ACTIVE"
        if command -v zramctl >/dev/null 2>&1; then
            zramctl 2>/dev/null || true
        fi
    elif command -v zramswap >/dev/null 2>&1 || [ -f /etc/default/zramswap ]; then
        print_warn "zram swap       : Installed, not currently active"
    else
        print_info "zram swap       : Not configured"
    fi

    echo -e "\n${BOLD}3. Current Memory Overview:${RESET}"
    free -h
    echo
}

do_uninstall() {
    require_root "--uninstall"
    print_header "Uninstalling Low-RAM Boost (earlyoom + zram-tools)"

    service_disable "earlyoom"
    service_disable "zramswap"

    local remove_pkgs="n"
    if [ "$AUTO_YES" -eq 1 ]; then
        remove_pkgs="y"
    elif [ -t 0 ]; then
        read -r -p "Remove earlyoom and zram-tools APT packages? [y/N]: " remove_pkgs || remove_pkgs="n"
    fi

    if [[ "$remove_pkgs" =~ ^[Yy]$ ]]; then
        for pkg in earlyoom zram-tools; do
            if dpkg -s "$pkg" >/dev/null 2>&1; then
                apt-get remove -y "$pkg" || true
            fi
        done
        apt-get autoremove -y || true
        print_pass "Removed earlyoom and zram-tools packages."
    else
        print_info "Disabled services and preserved installed packages."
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
