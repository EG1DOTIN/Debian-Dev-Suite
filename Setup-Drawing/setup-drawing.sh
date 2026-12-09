#!/usr/bin/env bash
# ==============================================================================
# Setup-Drawing: Lightweight Canvas Drawing & PDF Annotation Suite
# ==============================================================================
# Installs native, zero-telemetry open-source Linux drawing & annotation tools:
#   - KolourPaint  (https://github.com/KDE/kolourpaint) — Fast MS Paint-style
#                   raster pixel editor for quick UI mockups, cropping, arrows,
#                   and screenshot edits (~20-40 MB active RAM, 0 MB idle).
#   - Xournal++    (https://github.com/xournalpp/xournalpp) — Native C++/GTK3
#                   handwriting, stylus/mouse sketching, whiteboard, and PDF
#                   annotation tool (~30-50 MB active RAM, 0 MB idle).
#
# Both applications launch on demand with zero background services or telemetry.
#
# Usage:
#   sudo ./setup-drawing.sh --install      # Install both KolourPaint & Xournal++
#   sudo ./setup-drawing.sh --kolourpaint  # Install KolourPaint only
#   sudo ./setup-drawing.sh --xournalpp    # Install Xournal++ only
#        ./setup-drawing.sh --status       # Rootless status check
#   sudo ./setup-drawing.sh --uninstall    # Remove installed drawing packages
#        ./setup-drawing.sh --help         # Show usage help
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -n "${PKEXEC_UID:-}" ]; then
    TARGET_USER="$(getent passwd "$PKEXEC_UID" 2>/dev/null | cut -d: -f1 || echo "${SUDO_USER:-$USER}")"
else
    TARGET_USER="${SUDO_USER:-$USER}"
fi
TARGET_HOME="$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || echo "${HOME:-/home/$TARGET_USER}")"

AUTO_YES=0

# Colors
if [ -t 1 ]; then
    BLUE='\033[0;34m'
    GREEN='\033[0;32m'
    YELLOW='\033[1;33m'
    RED='\033[0;31m'
    CYAN='\033[0;36m'
    BOLD='\033[1m'
    NC='\033[0m'
else
    BLUE='' GREEN='' YELLOW='' RED='' CYAN='' BOLD='' NC=''
fi

print_header() {
    echo -e "\n${BLUE}============================================================${NC}"
    echo -e "${BOLD}$1${NC}"
    echo -e "${BLUE}============================================================${NC}"
}
print_pass() { echo -e "${GREEN}[OK]${NC}    $1"; }
print_warn() { echo -e "${YELLOW}[WARN]${NC}  $1"; }
print_fail() { echo -e "${RED}[ERR]${NC}   $1"; }
print_info() { echo -e "${CYAN}[INFO]${NC}  $1"; }

show_help() {
    cat << 'EOF'
Setup-Drawing — Lightweight Canvas Drawing & PDF Annotation Tools

Usage:
  ./setup-drawing.sh [OPTIONS]

Options:
  -i, --install       Install both KolourPaint and Xournal++ (default with sudo)
      --kolourpaint   Install KolourPaint only (KDE fast raster pixel/diagram editor)
      --xournalpp     Install Xournal++ only (GTK3 whiteboard & PDF annotator)
  -s, --status        Show installation status and versions (rootless)
  -u, --uninstall     Remove KolourPaint and/or Xournal++ packages
  -y, --yes           Non-interactive mode (assume yes to prompts)
  -h, --help          Show this help message

Details:
  - KolourPaint : github.com/KDE/kolourpaint (GPL-2.0+ / LGPL-2.0+)
  - Xournal++   : github.com/xournalpp/xournalpp (GPL-2.0)
  - Zero Telemetry & Zero Idle RAM: native on-demand GUI binaries without daemons.
EOF
}

require_root() {
    if [ "${EUID:-$(id -u)}" -ne 0 ]; then
        print_fail "Root privileges are required for package installation/removal."
        print_info "Re-run with: sudo $0 $*"
        exit 1
    fi
}

install_apt_packages() {
    local pkgs=("$@")
    local to_install=()

    for pkg in "${pkgs[@]}"; do
        if dpkg -s "$pkg" >/dev/null 2>&1; then
            print_pass "$pkg is already installed."
        else
            to_install+=("$pkg")
        fi
    done

    if [ ${#to_install[@]} -eq 0 ]; then
        return 0
    fi

    require_root "--install"
    print_info "Updating APT package index..."
    apt-get update -qq
    print_info "Installing: ${to_install[*]} ..."
    DEBIAN_FRONTEND=noninteractive apt-get install -y "${to_install[@]}"
    print_pass "Installed: ${to_install[*]}"
}

do_install() {
    local mode="${1:-all}"

    case "$mode" in
        all)
            print_header "Installing Drawing & Annotation Suite (KolourPaint + Xournal++)"
            install_apt_packages kolourpaint xournalpp
            ;;
        kolourpaint)
            print_header "Installing KolourPaint"
            install_apt_packages kolourpaint
            ;;
        xournalpp)
            print_header "Installing Xournal++"
            install_apt_packages xournalpp
            ;;
        *)
            print_fail "Unknown install mode: $mode"
            exit 1
            ;;
    esac

    echo
    print_pass "Drawing tools setup complete (Target user: $TARGET_USER)."
    print_info "Launch on demand via app menu or run: kolourpaint & / xournalpp &"
}

do_status() {
    print_header "Drawing & Annotation Tools Status"

    if command -v kolourpaint >/dev/null 2>&1; then
        local kp_ver
        kp_ver="$(kolourpaint --version 2>/dev/null | head -n1 || dpkg-query -W -f='${Version}\n' kolourpaint 2>/dev/null || echo 'Installed')"
        print_pass "KolourPaint : $kp_ver ($(command -v kolourpaint))"
    else
        print_info "KolourPaint : Not installed"
    fi

    if command -v xournalpp >/dev/null 2>&1; then
        local xpp_ver
        xpp_ver="$(xournalpp --version 2>/dev/null | head -n1 || dpkg-query -W -f='${Version}\n' xournalpp 2>/dev/null || echo 'Installed')"
        print_pass "Xournal++   : $xpp_ver ($(command -v xournalpp))"
    else
        print_info "Xournal++   : Not installed"
    fi

    echo "  - Idle Daemons : None (0 MB background RAM, zero telemetry)"
    echo
}

do_uninstall() {
    print_header "Uninstalling Drawing & Annotation Tools"

    local installed=()
    for pkg in kolourpaint xournalpp; do
        if dpkg -s "$pkg" >/dev/null 2>&1; then
            installed+=("$pkg")
        fi
    done

    if [ ${#installed[@]} -eq 0 ]; then
        print_info "Neither KolourPaint nor Xournal++ is installed via APT."
        return 0
    fi

    local remove_pkgs="n"
    if [ "$AUTO_YES" -eq 1 ]; then
        remove_pkgs="y"
    elif [ -t 0 ]; then
        read -r -p "Uninstall ${installed[*]} packages? [y/N]: " remove_pkgs || remove_pkgs="n"
    else
        print_warn "Non-interactive shell without --yes; skipping package removal."
    fi

    if [[ "$remove_pkgs" =~ ^[Yy]$ ]]; then
        require_root "--uninstall"
        DEBIAN_FRONTEND=noninteractive apt-get remove -y "${installed[@]}"
        print_pass "Removed packages: ${installed[*]}"
        print_info "User documents and optional settings in '$TARGET_HOME/.config' were preserved."
    else
        print_info "Skipped package removal."
    fi
}

ACTION=""
INSTALL_MODE="all"

while [ $# -gt 0 ]; do
    case "$1" in
        --yes|-y) AUTO_YES=1; shift ;;
        --install|-i) ACTION="install"; INSTALL_MODE="all"; shift ;;
        --kolourpaint) ACTION="install"; INSTALL_MODE="kolourpaint"; shift ;;
        --xournalpp) ACTION="install"; INSTALL_MODE="xournalpp"; shift ;;
        --status|-s) ACTION="status"; shift ;;
        --uninstall|-u) ACTION="uninstall"; shift ;;
        --help|-h) show_help; exit 0 ;;
        *)
            print_fail "Unknown option: $1"
            show_help
            exit 1
            ;;
    esac
done

if [ -z "$ACTION" ]; then
    if [ -t 0 ]; then
        print_header "Setup-Drawing — Interactive Menu"
        echo "  1) Install Both (KolourPaint + Xournal++)"
        echo "  2) Install KolourPaint only"
        echo "  3) Install Xournal++ only"
        echo "  4) Check Status (rootless)"
        echo "  5) Uninstall Packages"
        echo "  6) Exit"
        read -r -p "Select an option [1-6]: " choice || choice="6"
        case "$choice" in
            1) ACTION="install"; INSTALL_MODE="all" ;;
            2) ACTION="install"; INSTALL_MODE="kolourpaint" ;;
            3) ACTION="install"; INSTALL_MODE="xournalpp" ;;
            4) ACTION="status" ;;
            5) ACTION="uninstall" ;;
            *) exit 0 ;;
        esac
    else
        show_help
        exit 0
    fi
fi

case "$ACTION" in
    install) do_install "$INSTALL_MODE" ;;
    status) do_status ;;
    uninstall) do_uninstall ;;
esac
