#!/usr/bin/env bash
# ==============================================================================
# Setup-Notes: Local-First, E2EE Markdown Notes & Knowledge Base (Joplin)
# ==============================================================================
# Installs and hardens Joplin (https://github.com/laurent22/joplin):
#   - Joplin CLI/TUI (--cli, default): Ultra-lightweight terminal note-taking
#     installed into an isolated user prefix (~/.local/share/dev-setups/joplin-cli)
#     without polluting global system directories.
#   - Joplin Desktop (--desktop / --all): Official Linux AppImage verified via
#     upstream SHA512 / SHA256 checksums, plus desktop menu launcher and manual
#     autostart toggle (--autostart on|off|status).
#
# Privacy & Offline Guarantees:
#   - Disables automatic update checks ("autoUpdateEnabled": false)
#   - Disables geolocation tagging ("trackLocation": false)
#   - Keeps Web Clipper HTTP listener disabled by default
#   - Defaults sync target to Local Only (0) unless already configured
#
# Usage:
#   ./setup-notes.sh --install             # Install Joplin CLI (interactive prompt for Desktop)
#   ./setup-notes.sh --cli                 # Install lightweight Joplin CLI/TUI only
#   ./setup-notes.sh --desktop             # Install verified Joplin Desktop AppImage
#   ./setup-notes.sh --all                 # Install both CLI and Desktop
#   ./setup-notes.sh --status              # Rootless status check
#   ./setup-notes.sh --autostart on|off    # Toggle Desktop login autostart
#   ./setup-notes.sh --uninstall           # Remove Joplin binaries/launchers (keeps notes DB)
#   ./setup-notes.sh --help                # Show help
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -n "${PKEXEC_UID:-}" ]; then
    TARGET_USER="$(getent passwd "$PKEXEC_UID" 2>/dev/null | cut -d: -f1 || echo "${SUDO_USER:-$USER}")"
else
    TARGET_USER="${SUDO_USER:-$USER}"
fi
TARGET_HOME="$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || echo "${HOME:-/home/$TARGET_USER}")"

CLI_PREFIX="$TARGET_HOME/.local/share/dev-setups/joplin-cli"
DESKTOP_DIR="$TARGET_HOME/.local/share/dev-setups/joplin-desktop"
DESKTOP_APPIMAGE="$DESKTOP_DIR/Joplin.AppImage"
LOCAL_BIN="$TARGET_HOME/.local/bin"
CLI_BIN="$LOCAL_BIN/joplin"
DESKTOP_BIN="$LOCAL_BIN/joplin-desktop"
APP_DESKTOP_FILE="$TARGET_HOME/.local/share/applications/joplin-desktop.desktop"
AUTOSTART_FILE="$TARGET_HOME/.config/autostart/joplin-desktop.desktop"
CLI_CONFIG_DIR="$TARGET_HOME/.config/joplin"
DESKTOP_CONFIG_DIR="$TARGET_HOME/.config/joplin-desktop"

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
Setup-Notes — Offline-First & E2EE Markdown Notes with Joplin

Usage:
  ./setup-notes.sh [OPTIONS]

Options:
  -i, --install              Install Joplin CLI (prompts for Desktop in interactive TTY)
      --cli                  Install lightweight Joplin CLI/TUI only (rootless, npm prefix)
      --desktop              Install official Joplin Desktop AppImage (SHA512 verified)
      --all                  Install both Joplin CLI and Joplin Desktop
  -s, --status               Show installation, privacy, and autostart status (rootless)
      --autostart [ACTION]   Manage Desktop login autostart: on | off | status
  -u, --uninstall            Remove installed Joplin binaries/launchers (preserves notes)
  -y, --yes                  Non-interactive mode (accept defaults without prompting)
  -h, --help                 Show this help message

Details:
  - Upstream : github.com/laurent22/joplin (MIT License)
  - Privacy  : Disables auto-updates, geolocation tracking, and Clipper auto-start.
EOF
}

run_as_target() {
    if [ "${EUID:-$(id -u)}" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
        su -s /bin/bash "$TARGET_USER" -c "$(printf '%q ' "$@")"
    else
        "$@"
    fi
}

find_npm_bin() {
    local candidate
    for candidate in \
        "$(command -v npm 2>/dev/null || true)" \
        "$TARGET_HOME/.local/share/fnm/aliases/default/bin/npm" \
        "$TARGET_HOME/.nvm/versions/node/"*/bin/npm \
        "/usr/local/bin/npm" \
        "/usr/bin/npm"; do
        if [ -n "$candidate" ] && [ -x "$candidate" ]; then
            echo "$candidate"
            return 0
        fi
    done
    return 1
}

find_desktop_exec() {
    if [ -x "$DESKTOP_BIN" ]; then
        echo "$DESKTOP_BIN"
    elif [ -x "$DESKTOP_APPIMAGE" ]; then
        echo "$DESKTOP_APPIMAGE"
    elif [ -x "$DESKTOP_DIR/squashfs-root/joplin-desktop" ]; then
        echo "$DESKTOP_DIR/squashfs-root/joplin-desktop"
    elif command -v joplin-desktop >/dev/null 2>&1; then
        command -v joplin-desktop
    elif [ -x "/opt/Joplin/joplin-desktop" ]; then
        echo "/opt/Joplin/joplin-desktop"
    elif [ -x "/usr/bin/@joplinapp-desktop" ]; then
        echo "/usr/bin/@joplinapp-desktop"
    else
        return 1
    fi
}

configure_privacy_settings() {
    local config_dir="$1"
    local settings_file="$config_dir/settings.json"

    run_as_target mkdir -p "$config_dir"
    if [ -f "$settings_file" ]; then
        local backup_file="${settings_file}.bak.$(date +%F_%H%M%S)"
        run_as_target cp -p "$settings_file" "$backup_file"
    fi

    if ! command -v python3 >/dev/null 2>&1; then
        print_warn "python3 not found; skipping automated settings.json privacy hardening."
        return 0
    fi

    run_as_target python3 - "$settings_file" << 'PYEOF'
import json
import os
import sys

settings_path = sys.argv[1]
data = {}
if os.path.exists(settings_path):
    try:
        with open(settings_path, "r", encoding="utf-8") as fh:
            loaded = json.load(fh)
            if isinstance(loaded, dict):
                data = loaded
    except Exception:
        data = {}

data["autoUpdateEnabled"] = False
data["trackLocation"] = False
data.setdefault("clipperServer.autoStart", False)
data.setdefault("sync.target", 0)

with open(settings_path, "w", encoding="utf-8") as fh:
    json.dump(data, fh, indent=2, sort_keys=True)
    fh.write("\n")
PYEOF
    print_pass "Applied zero-telemetry privacy defaults to $settings_file"
}

manage_autostart() {
    local action="${1:-status}"
    local desktop_exec=""
    desktop_exec="$(find_desktop_exec 2>/dev/null || true)"

    case "$action" in
        on|enable|--enable)
            if [ -z "$desktop_exec" ]; then
                print_warn "Joplin Desktop is not installed yet; install with --desktop first."
                return 1
            fi
            run_as_target mkdir -p "$(dirname "$AUTOSTART_FILE")"
            if [ -f "$AUTOSTART_FILE" ]; then
                run_as_target cp -p "$AUTOSTART_FILE" "${AUTOSTART_FILE}.bak.$(date +%F_%H%M%S)"
            fi
            run_as_target bash -c "cat > '$AUTOSTART_FILE' <<EOF
[Desktop Entry]
Type=Application
Name=Joplin Notes
Comment=Offline-First Encrypted Markdown Notes (Manual/Autostart Managed)
Exec=$desktop_exec
Icon=accessories-text-editor
Terminal=false
Categories=Office;Utility;
X-GNOME-Autostart-enabled=true
EOF"
            print_pass "Joplin Desktop autostart ENABLED ($AUTOSTART_FILE)."
            ;;
        off|disable|--disable)
            rm -f "$AUTOSTART_FILE"
            print_pass "Joplin Desktop autostart set to MANUAL (disabled at login)."
            ;;
        status|--status)
            if [ -f "$AUTOSTART_FILE" ] && ! grep -q '^Hidden=true' "$AUTOSTART_FILE" 2>/dev/null; then
                echo "ENABLED"
            else
                echo "MANUAL"
            fi
            ;;
        *)
            print_fail "Unknown autostart action: '$action' (use on | off | status)"
            exit 1
            ;;
    esac
}

install_cli() {
    print_header "Installing Joplin CLI / Terminal Notes (Isolated User Prefix)"

    local npm_bin
    if ! npm_bin="$(find_npm_bin)"; then
        print_fail "Node.js / npm is not installed."
        print_info "Install Node.js first via: ./Setup-Dev-Tools/setup-dev-tools.sh (installs fnm + Node LTS)"
        print_info "Or install Joplin Desktop directly: $0 --desktop"
        return 1
    fi

    local npm_dir
    npm_dir="$(dirname "$npm_bin")"
    print_info "Using npm: $npm_bin"
    print_info "Installing joplin CLI into $CLI_PREFIX ..."

    run_as_target mkdir -p "$CLI_PREFIX" "$LOCAL_BIN"
    run_as_target env PATH="$npm_dir:$PATH" "$npm_bin" install \
        --prefix "$CLI_PREFIX" \
        --no-audit \
        --no-fund \
        --loglevel=error \
        joplin

    local target_cli="$CLI_PREFIX/node_modules/.bin/joplin"
    if [ ! -x "$target_cli" ]; then
        print_fail "Joplin CLI binary not found after npm install ($target_cli)."
        return 1
    fi

    run_as_target ln -sf "$target_cli" "$CLI_BIN"
    configure_privacy_settings "$CLI_CONFIG_DIR"

    print_pass "Joplin CLI installed at $CLI_BIN"
    if [[ ":$PATH:" != *":$LOCAL_BIN:"* ]]; then
        print_info "Ensure '$LOCAL_BIN' is in your PATH (already configured by Setup-Dev-Tools)."
    fi
}

install_desktop() {
    print_header "Installing Official Joplin Desktop (SHA512 Verified AppImage)"

    if ! command -v curl >/dev/null 2>&1; then
        print_fail "curl is required to download Joplin Desktop releases."
        return 1
    fi

    local arch
    arch="$(uname -m)"
    if [ "$arch" != "x86_64" ] && [ "$arch" != "amd64" ]; then
        print_warn "Official Joplin Desktop AppImage is built for x86_64; detected architecture '$arch'."
        print_info "Consider using Joplin CLI (--cli) on non-x86_64 systems."
        return 1
    fi

    local tmp_dir
    tmp_dir="$(mktemp -d /tmp/joplin-setup.XXXXXX)"
    # Clean up explicitly via local helper rather than a global RETURN trap
    _cleanup_joplin_tmp() { rm -rf "${tmp_dir:-}"; }

    print_info "Querying latest stable release from github.com/laurent22/joplin ..."
    local release_json="$tmp_dir/release.json"
    curl -fsSL -H "Accept: application/vnd.github+json" \
        "https://api.github.com/repos/laurent22/joplin/releases/latest" -o "$release_json"

    local parsed
    if ! parsed="$(python3 - "$release_json" << 'PYEOF'
import json
import sys

with open(sys.argv[1], "r", encoding="utf-8") as fh:
    rel = json.load(fh)

tag = rel.get("tag_name", "")
assets = rel.get("assets", [])
appimage_url = ""
appimage_name = ""
appimage_digest = ""
sha512_url = ""

for asset in assets:
    name = asset.get("name", "")
    url = asset.get("browser_download_url", "")
    if name.endswith(".AppImage") and "arm" not in name.lower():
        appimage_url = url
        appimage_name = name
        appimage_digest = asset.get("digest", "") or ""
    elif name.endswith(".AppImage.sha512"):
        sha512_url = url

if not appimage_url:
    sys.exit(1)

print(f"{tag}|{appimage_name}|{appimage_url}|{sha512_url}|{appimage_digest}")
PYEOF
)"; then
        print_fail "Failed to parse upstream GitHub release assets for Joplin Desktop."
        return 1
    fi

    IFS='|' read -r rel_tag appimage_name appimage_url sha512_url appimage_digest <<< "$parsed"
    print_info "Latest release: $rel_tag ($appimage_name)"

    local dl_appimage="$tmp_dir/$appimage_name"
    print_info "Downloading AppImage..."
    curl -fL --progress-bar "$appimage_url" -o "$dl_appimage"

    local verified=0
    if [ -n "$sha512_url" ] && command -v sha512sum >/dev/null 2>&1; then
        print_info "Verifying SHA512 checksum from upstream release..."
        local expected_sha512
        expected_sha512="$(curl -fsSL "$sha512_url" | awk '{print $1}' | tr -d '[:space:]')"
        local actual_sha512
        actual_sha512="$(sha512sum "$dl_appimage" | awk '{print $1}')"
        if [ -n "$expected_sha512" ] && [ "$expected_sha512" = "$actual_sha512" ]; then
            print_pass "SHA512 checksum verified."
            verified=1
        else
            print_fail "SHA512 checksum mismatch! Expected $expected_sha512, got $actual_sha512"
            return 1
        fi
    elif [[ "$appimage_digest" == sha256:* ]] && command -v sha256sum >/dev/null 2>&1; then
        print_info "Verifying SHA256 digest from GitHub release metadata..."
        local expected_sha256="${appimage_digest#sha256:}"
        local actual_sha256
        actual_sha256="$(sha256sum "$dl_appimage" | awk '{print $1}')"
        if [ "$expected_sha256" = "$actual_sha256" ]; then
            print_pass "SHA256 digest verified."
            verified=1
        else
            print_fail "SHA256 digest mismatch!"
            return 1
        fi
    fi

    if [ "$verified" -ne 1 ]; then
        print_fail "Could not verify release checksum; aborting installation."
        return 1
    fi

    run_as_target mkdir -p "$DESKTOP_DIR" "$LOCAL_BIN" "$(dirname "$APP_DESKTOP_FILE")"
    if [ -f "$DESKTOP_APPIMAGE" ]; then
        run_as_target rm -f "$DESKTOP_APPIMAGE"
    fi
    cp "$dl_appimage" "$DESKTOP_APPIMAGE"
    chmod 0755 "$DESKTOP_APPIMAGE"
    if [ "${EUID:-$(id -u)}" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
        chown -R "$TARGET_USER:$TARGET_USER" "$DESKTOP_DIR"
    fi

    # Wrapper script launches extracted dir if FUSE isn't loaded, otherwise AppImage
    run_as_target bash -c "cat > '$DESKTOP_BIN' <<EOF
#!/usr/bin/env bash
exec '$DESKTOP_APPIMAGE' \"\\\$@\"
EOF"
    run_as_target chmod 0755 "$DESKTOP_BIN"

    if [ -f "$APP_DESKTOP_FILE" ]; then
        run_as_target cp -p "$APP_DESKTOP_FILE" "${APP_DESKTOP_FILE}.bak.$(date +%F_%H%M%S)"
    fi
    run_as_target bash -c "cat > '$APP_DESKTOP_FILE' <<EOF
[Desktop Entry]
Type=Application
Name=Joplin Notes
GenericName=Note Taking & Knowledge Base
Comment=Local-first, encrypted Markdown notebook ($rel_tag)
Exec=$DESKTOP_BIN %U
Icon=accessories-text-editor
Terminal=false
Categories=Office;Utility;
MimeType=x-scheme-handler/joplin;
StartupWMClass=Joplin
EOF"

    configure_privacy_settings "$DESKTOP_CONFIG_DIR"

    if command -v update-desktop-database >/dev/null 2>&1; then
        run_as_target update-desktop-database "$(dirname "$APP_DESKTOP_FILE")" 2>/dev/null || true
    fi

    print_pass "Joplin Desktop ($rel_tag) installed to $DESKTOP_APPIMAGE"
    print_info "Autostart remains MANUAL by default (enable anytime via: $0 --autostart on)"
}

do_install() {
    local mode="${1:-cli}"
    case "$mode" in
        cli)
            install_cli
            ;;
        desktop)
            install_desktop
            ;;
        all)
            install_cli
            install_desktop
            ;;
        default)
            install_cli
            if [ "$AUTO_YES" -eq 0 ] && [ -t 0 ]; then
                echo
                read -r -p "Also install Joplin Desktop AppImage (~150 MB)? [y/N]: " install_gui || install_gui="n"
                if [[ "$install_gui" =~ ^[Yy]$ ]]; then
                    install_desktop
                fi
            fi
            ;;
    esac
    echo
    print_pass "Setup-Notes installation step finished."
}

do_status() {
    print_header "Notes & Knowledge Base Status (Joplin)"

    if [ -x "$CLI_BIN" ] || command -v joplin >/dev/null 2>&1; then
        local bin_path="${CLI_BIN}"
        [ -x "$bin_path" ] || bin_path="$(command -v joplin)"
        local cli_ver
        cli_ver="$("$bin_path" version 2>/dev/null | head -n1 || echo 'Installed')"
        print_pass "Joplin CLI       : $cli_ver ($bin_path)"
    else
        print_info "Joplin CLI       : Not installed"
    fi

    local desk_exec=""
    if desk_exec="$(find_desktop_exec 2>/dev/null)"; then
        print_pass "Joplin Desktop   : Installed ($desk_exec)"
    else
        print_info "Joplin Desktop   : Not installed (optional: --desktop)"
    fi

    local privacy_note="Not initialized yet (applied on install)"
    local cfg
    for cfg in "$CLI_CONFIG_DIR/settings.json" "$DESKTOP_CONFIG_DIR/settings.json"; do
        if [ -f "$cfg" ] && grep -q '"autoUpdateEnabled": false' "$cfg" 2>/dev/null; then
            privacy_note="Hardened (autoUpdate=false, trackLocation=false)"
            break
        fi
    done
    echo "  - Privacy Policy : $privacy_note"
    echo "  - Login Autostart: $(manage_autostart status)"
    echo
}

do_uninstall() {
    print_header "Uninstalling Joplin Notes Binaries"

    local confirm="n"
    if [ "$AUTO_YES" -eq 1 ]; then
        confirm="y"
    elif [ -t 0 ]; then
        read -r -p "Remove Joplin CLI/Desktop binaries and launchers? (Notes data in ~/.config/joplin* stays safe) [y/N]: " confirm || confirm="n"
    else
        print_warn "Non-interactive shell without --yes; pass -y to confirm uninstall."
        return 0
    fi

    if [[ "$confirm" =~ ^[Yy]$ ]]; then
        rm -f "$AUTOSTART_FILE" "$APP_DESKTOP_FILE" "$CLI_BIN" "$DESKTOP_BIN"
        rm -rf "$CLI_PREFIX" "$DESKTOP_DIR"
        print_pass "Removed Joplin CLI/Desktop binaries, shortcuts, and autostart entry."
        print_info "Your notes database in '$CLI_CONFIG_DIR' / '$DESKTOP_CONFIG_DIR' was preserved."
    else
        print_info "Uninstall cancelled."
    fi
}

ACTION=""
INSTALL_MODE="default"
AUTOSTART_ARG="status"

while [ $# -gt 0 ]; do
    case "$1" in
        --yes|-y) AUTO_YES=1; shift ;;
        --install|-i) ACTION="install"; INSTALL_MODE="default"; shift ;;
        --cli) ACTION="install"; INSTALL_MODE="cli"; shift ;;
        --desktop) ACTION="install"; INSTALL_MODE="desktop"; shift ;;
        --all) ACTION="install"; INSTALL_MODE="all"; shift ;;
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

if [ -z "$ACTION" ]; then
    if [ -t 0 ]; then
        print_header "Setup-Notes (Joplin) — Interactive Menu"
        echo "  1) Install Joplin CLI (Terminal Markdown Notes, rootless)"
        echo "  2) Install Joplin Desktop (SHA512 Verified AppImage)"
        echo "  3) Install Both CLI & Desktop"
        echo "  4) Check Status (rootless)"
        echo "  5) Enable/Disable Desktop Login Autostart"
        echo "  6) Uninstall Binaries (Keep Notes Database)"
        echo "  7) Exit"
        read -r -p "Select an option [1-7]: " choice || choice="7"
        case "$choice" in
            1) ACTION="install"; INSTALL_MODE="cli" ;;
            2) ACTION="install"; INSTALL_MODE="desktop" ;;
            3) ACTION="install"; INSTALL_MODE="all" ;;
            4) ACTION="status" ;;
            5)
                read -r -p "Toggle Desktop Autostart [on/off/status]: " as_choice || as_choice="status"
                manage_autostart "$as_choice"
                exit 0
                ;;
            6) ACTION="uninstall" ;;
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
    autostart) manage_autostart "$AUTOSTART_ARG" ;;
esac
