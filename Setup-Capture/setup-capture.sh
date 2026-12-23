#!/usr/bin/env bash
# ==============================================================================
# Setup-Capture — Flameshot Screenshots & SimpleScreenRecorder Video Capture
# Part of the Debian Dev Suite (100% FOSS, Zero Telemetry)
#
# Installs lightweight Qt/C++ screenshot annotation (Flameshot) and low-RAM
# X11 screen recording (SimpleScreenRecorder) for bug reports & dev demos.
# Dual Init & Session Aware: notes Wayland vs X11 behavior clearly.
#
# USAGE:
#   ./setup-capture.sh --install
#   ./setup-capture.sh --status
#   ./setup-capture.sh --autostart [on|off|status]
#   ./setup-capture.sh --uninstall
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

AUTOSTART_DIR="$TARGET_HOME/.config/autostart"
AUTOSTART_FILE="$AUTOSTART_DIR/flameshot.desktop"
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
Usage: ./setup-capture.sh [OPTION]

Installs lightweight Qt developer capture utilities:
  - Flameshot (screenshots + arrows/blur/text annotation)
  - SimpleScreenRecorder (low-CPU X11 screen & audio recording)

Options:
  --install, -i          Install flameshot and simplescreenrecorder via APT
  --status, -s           Check installed binaries, display server, & tray autostart
  --autostart [on|off]   Enable or disable Flameshot tray daemon on desktop login
  --uninstall, -u        Remove autostart hook and optionally uninstall packages
  -y, --yes              Non-interactive mode
  --help, -h             Show this help message
EOF
}

do_install() {
    print_header "Installing Lightweight Dev Capture Suite (Flameshot + SSR)"

    local need_flameshot=false
    local need_ssr=false
    dpkg -s flameshot >/dev/null 2>&1 || need_flameshot=true
    dpkg -s simplescreenrecorder >/dev/null 2>&1 || need_ssr=true

    if [ "$need_flameshot" = true ] || [ "$need_ssr" = true ]; then
        local apt_prefix=()
        if [ "${EUID:-$(id -u)}" -ne 0 ]; then
            if [ ! -t 0 ] && ! sudo -n true >/dev/null 2>&1; then
                print_fail "Root privileges required to install APT packages (non-interactive session detected)."
                print_info "Run via GUI Manager (pkexec) or in terminal: sudo ./Setup-Capture/setup-capture.sh --install"
                return 1
            fi
            apt_prefix=(sudo)
        fi

        print_info "Refreshing APT package lists..."
        "${apt_prefix[@]}" apt-get update

        local missing=()
        [ "$need_flameshot" = true ] && missing+=(flameshot)
        if [ "$need_ssr" = true ]; then
            if apt-cache policy simplescreenrecorder 2>/dev/null | grep -qE 'Candidate:\s*[^ (]'; then
                missing+=(simplescreenrecorder)
            else
                print_warn "simplescreenrecorder not found in APT repos; installing flameshot only."
            fi
        fi

        if [ "${#missing[@]}" -gt 0 ]; then
            print_info "Installing: ${missing[*]}..."
            DEBIAN_FRONTEND=noninteractive "${apt_prefix[@]}" apt-get install -y "${missing[@]}"
        fi
    else
        print_pass "Capture tools already installed."
    fi

    # Enable Flameshot tray autostart by default only on first install (preserve prior --autostart off)
    if [ ! -f "$AUTOSTART_FILE" ]; then
        manage_autostart on || true
    fi

    echo
    if [ "${XDG_SESSION_TYPE:-x11}" = "wayland" ]; then
        print_warn "Wayland session detected: SimpleScreenRecorder works best on X11 sessions."
    fi
    print_info "Quick Tip: Bind PrintScreen to 'flameshot gui' for instant annotated screenshots."
    do_status
}

manage_autostart() {
    local action="${1:-status}"
    case "$action" in
        enable|on|auto|--enable|--on|yes)
            mkdir -p "$AUTOSTART_DIR"
            cat > "$AUTOSTART_FILE" << 'EOF'
[Desktop Entry]
Type=Application
Name=Flameshot
Comment=Powerful yet simple screenshot software
Exec=flameshot
Icon=org.flameshot.Flameshot
Terminal=false
Hidden=false
X-GNOME-Autostart-enabled=true
EOF
            chmod 644 "$AUTOSTART_FILE"
            if [ "${EUID:-$(id -u)}" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
                chown "$TARGET_USER:$TARGET_GROUP" "$TARGET_HOME/.config" "$AUTOSTART_DIR" "$AUTOSTART_FILE" 2>/dev/null || true
            fi
            print_pass "Flameshot tray autostart ENABLED ($AUTOSTART_FILE)."
            ;;
        disable|off|on-demand|manual|--disable|--off|no)
            mkdir -p "$AUTOSTART_DIR"
            cat > "$AUTOSTART_FILE" << 'EOF'
[Desktop Entry]
Type=Application
Name=Flameshot
Comment=Powerful yet simple screenshot software
Exec=flameshot
Icon=org.flameshot.Flameshot
Terminal=false
Hidden=true
X-GNOME-Autostart-enabled=false
EOF
            chmod 644 "$AUTOSTART_FILE"
            if [ "${EUID:-$(id -u)}" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
                chown "$TARGET_USER:$TARGET_GROUP" "$TARGET_HOME/.config" "$AUTOSTART_DIR" "$AUTOSTART_FILE" 2>/dev/null || true
            fi
            print_info "Flameshot tray set to MANUAL start only ($AUTOSTART_FILE Hidden=true)."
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
    print_header "Developer Capture Tools Status"

    if command -v flameshot >/dev/null 2>&1; then
        print_pass "Flameshot            : $(flameshot --version 2>/dev/null | head -n1 || echo 'Installed')"
    else
        print_info "Flameshot            : Not installed"
    fi

    if command -v simplescreenrecorder >/dev/null 2>&1; then
        print_pass "SimpleScreenRecorder : Installed ($(command -v simplescreenrecorder))"
    else
        print_info "SimpleScreenRecorder : Not installed"
    fi

    echo "  - Session Type       : ${XDG_SESSION_TYPE:-x11}"
    echo "  - Tray Autostart     : $(manage_autostart status)"
    echo
}

do_uninstall() {
    print_header "Uninstalling Capture Tools"
    rm -f "$AUTOSTART_FILE"
    print_pass "Removed Flameshot autostart entry."

    local remove_pkgs="n"
    if [ "$AUTO_YES" -eq 1 ]; then
        remove_pkgs="y"
    elif [ -t 0 ]; then
        read -r -p "Uninstall flameshot and simplescreenrecorder packages? [y/N]: " remove_pkgs || remove_pkgs="n"
    fi

    if [[ "$remove_pkgs" =~ ^[Yy]$ ]]; then
        for pkg in flameshot simplescreenrecorder; do
            if dpkg -s "$pkg" >/dev/null 2>&1; then
                if [ "${EUID:-$(id -u)}" -eq 0 ]; then
                    apt-get remove -y "$pkg" || true
                else
                    sudo apt-get remove -y "$pkg" || true
                fi
            fi
        done
        print_pass "Removed capture packages."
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
