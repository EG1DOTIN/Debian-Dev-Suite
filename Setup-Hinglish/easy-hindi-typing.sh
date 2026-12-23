#!/usr/bin/env bash
# ==============================================================================
# Easy Hindi Typing — Localhost Launcher
# Part of Debian Dev Suite (100% Offline, Privacy-Focused)
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_USER="${SUDO_USER:-}"
if [ -z "$TARGET_USER" ] && [ -n "${PKEXEC_UID:-}" ]; then
    TARGET_USER="$(getent passwd "$PKEXEC_UID" 2>/dev/null | cut -d: -f1 || true)"
fi
TARGET_USER="${TARGET_USER:-${USER:-$(id -un)}}"
TARGET_HOME="$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || echo "${HOME:-/home/$TARGET_USER}")"
CANONICAL_APP_DIR="$TARGET_HOME/.local/share/dev-setups/easy-hindi-typing"

if [[ -d "$CANONICAL_APP_DIR" && -f "$CANONICAL_APP_DIR/main.py" ]]; then
    APP_DIR="$CANONICAL_APP_DIR"
    SERVER_PY="${CANONICAL_APP_DIR}/main.py"
elif [[ -d "$CANONICAL_APP_DIR" && -f "$CANONICAL_APP_DIR/server.py" ]]; then
    APP_DIR="$CANONICAL_APP_DIR"
    SERVER_PY="${CANONICAL_APP_DIR}/server.py"
else
    APP_DIR="${SCRIPT_DIR}/easy-hindi-typing"
    SERVER_PY="${SCRIPT_DIR}/main.py"
fi
TARGET_GROUP="$(id -gn "$TARGET_USER" 2>/dev/null || echo "$TARGET_USER")"
RUN_UID="${EUID:-$(id -u)}"
_init_state_dir() {
    local base_dir=""
    if [ -n "${XDG_RUNTIME_DIR:-}" ] && [ -d "${XDG_RUNTIME_DIR}" ] && [ ! -L "${XDG_RUNTIME_DIR}" ]; then
        local rt_uid rt_mode
        rt_uid="$(stat -c '%u' "${XDG_RUNTIME_DIR}" 2>/dev/null || echo "")"
        rt_mode="$(stat -c '%a' "${XDG_RUNTIME_DIR}" 2>/dev/null || echo "")"
        if [ "$rt_uid" = "$RUN_UID" ] && [ "$rt_mode" = "700" ]; then
            base_dir="${XDG_RUNTIME_DIR}/easy-hindi-typing"
        fi
    fi
    if [ -z "$base_dir" ]; then
        base_dir="${TARGET_HOME}/.local/state/easy-hindi-typing"
    fi
    mkdir -p "$base_dir"
    chmod 700 "$base_dir" 2>/dev/null || true
    if [ "$RUN_UID" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
        chown "$TARGET_USER:$TARGET_GROUP" "$base_dir" 2>/dev/null || true
    fi
    printf '%s' "$base_dir"
}
STATE_DIR="$(_init_state_dir)"
PID_FILE="${STATE_DIR}/server.pid"
LOG_FILE="${STATE_DIR}/server.log"
DEFAULT_PORT=8765
PORT="${DEFAULT_PORT}"

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

log_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
log_ok() { echo -e "${GREEN}[OK]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_err() { echo -e "${RED}[ERROR]${NC} $1"; }

_is_easy_hindi_pid() {
    local pid="$1"
    [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null || return 1
    local cmdline=""
    [ -r "/proc/${pid}/cmdline" ] && cmdline="$(tr '\0' ' ' < "/proc/${pid}/cmdline" 2>/dev/null || true)"
    case "$cmdline" in
        *easy-hindi-typing*|*Setup-Hinglish/main.py*) return 0 ;;
        *) return 1 ;;
    esac
}

is_server_running() {
    if [ -f "${PID_FILE}" ]; then
        local pid
        pid=$(cat "${PID_FILE}" 2>/dev/null || true)
        if _is_easy_hindi_pid "${pid}"; then
            return 0
        fi
    fi
    # Verify an Easy Hindi Typing instance responds on localhost (never match unrelated services)
    if command -v python3 >/dev/null 2>&1; then
        python3 - "${PORT}" <<'PYEOF' >/dev/null 2>&1 && return 0 || true
import sys, urllib.request
port = int(sys.argv[1])
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
with opener.open(f"http://127.0.0.1:{port}/index.html", timeout=0.6) as resp:
    body = resp.read(2048).decode("utf-8", errors="ignore")
    sys.exit(0 if "Easy Hindi Typing" in body else 1)
PYEOF
    fi
    return 1
}

open_url_in_browser() {
    local url="http://127.0.0.1:${PORT}"
    log_info "Opening browser at: ${url}"

    if command -v x-www-browser >/dev/null 2>&1; then
        x-www-browser "${url}" >/dev/null 2>&1 &
    elif command -v xdg-open >/dev/null 2>&1; then
        xdg-open "${url}" >/dev/null 2>&1 &
    elif command -v firefox >/dev/null 2>&1; then
        firefox "${url}" >/dev/null 2>&1 &
    elif command -v chromium >/dev/null 2>&1; then
        chromium "${url}" >/dev/null 2>&1 &
    elif command -v google-chrome >/dev/null 2>&1; then
        google-chrome "${url}" >/dev/null 2>&1 &
    else
        log_warn "Could not detect default GUI browser. Please open ${url} manually."
    fi
}

start_server() {
    if is_server_running; then
        log_ok "Easy Hindi Typing server is already running on port ${PORT}."
        open_url_in_browser
        return 0
    fi

    log_info "Starting Easy Hindi Typing localhost server on 127.0.0.1:${PORT}..."
    nohup python3 "${SERVER_PY}" --port "${PORT}" --web-dir "${APP_DIR}" --no-browser > "${LOG_FILE}" 2>&1 &
    local server_pid=$!
    disown "${server_pid}" 2>/dev/null || true
    echo "${server_pid}" > "${PID_FILE}"

    # Wait briefly for socket readiness
    sleep 0.8
    if is_server_running; then
        log_ok "Easy Hindi Typing server is active (PID: ${server_pid})."
        open_url_in_browser
    else
        log_err "Failed to start server. Log output:"
        cat "${LOG_FILE}"
        exit 1
    fi
}

stop_server() {
    local stopped=false
    if [ -f "${PID_FILE}" ]; then
        local pid
        pid=$(cat "${PID_FILE}" 2>/dev/null || true)
        if _is_easy_hindi_pid "${pid}"; then
            kill "${pid}" 2>/dev/null || true
            stopped=true
            log_ok "Easy Hindi Typing server stopped (PID: ${pid})."
        fi
        rm -f "${PID_FILE}"
    fi

    # Match only Python processes running Easy Hindi Typing (never blind fuser -k)
    local found_pid
    while IFS= read -r found_pid; do
        if _is_easy_hindi_pid "${found_pid}"; then
            kill "${found_pid}" 2>/dev/null || true
            stopped=true
            log_ok "Easy Hindi Typing server stopped (PID: ${found_pid})."
        fi
    done < <(pgrep -f "^([^ ]*/)?python3(\.[0-9]+)? .*(easy-hindi-typing.*(server|main)\.py|Setup-Hinglish/main\.py)" 2>/dev/null || true)

    if [ "$stopped" = true ]; then
        return 0
    else
        log_info "No running Easy Hindi Typing server found."
    fi
}

check_status() {
    if is_server_running; then
        log_ok "Easy Hindi Typing server is RUNNING on http://127.0.0.1:${PORT}"
    else
        log_info "Easy Hindi Typing server is NOT running."
    fi
}

install_desktop_entry() {
    log_info "Installing desktop menu entry and local CLI launcher..."
    local bin_dir="${TARGET_HOME}/.local/bin"
    local apps_dir="${TARGET_HOME}/.local/share/applications"
    local icons_dir="${TARGET_HOME}/.local/share/icons/hicolor/scalable/apps"
    local icons_fallback="${TARGET_HOME}/.local/share/icons"

    mkdir -p "${bin_dir}" "${apps_dir}" "${icons_dir}" "${icons_fallback}" "${CANONICAL_APP_DIR}"

    # Sync app files to standalone user directory (avoid copying onto self)
    local src_app_dir="${SCRIPT_DIR}/easy-hindi-typing"
    if [ -d "${src_app_dir}" ] && [ "${src_app_dir}" != "${CANONICAL_APP_DIR}" ]; then
        cp -rf "${src_app_dir}/"* "${CANONICAL_APP_DIR}/"
    fi
    if [ -f "${SCRIPT_DIR}/main.py" ] && [ "${SCRIPT_DIR}" != "${CANONICAL_APP_DIR}" ]; then
        cp -f "${SCRIPT_DIR}/main.py" "${CANONICAL_APP_DIR}/main.py"
        mkdir -p "${CANONICAL_APP_DIR}/src"
        [ -d "${SCRIPT_DIR}/src" ] && cp -rf "${SCRIPT_DIR}/src/"* "${CANONICAL_APP_DIR}/src/"
    fi
    if [ "${SCRIPT_DIR}" != "${CANONICAL_APP_DIR}" ] && [ -f "${SCRIPT_DIR}/easy-hindi-typing.sh" ]; then
        cp -f "${SCRIPT_DIR}/easy-hindi-typing.sh" "${CANONICAL_APP_DIR}/easy-hindi-typing.sh"
    fi
    [ -f "${CANONICAL_APP_DIR}/main.py" ] && chmod +x "${CANONICAL_APP_DIR}/main.py"
    [ -f "${CANONICAL_APP_DIR}/easy-hindi-typing.sh" ] && chmod +x "${CANONICAL_APP_DIR}/easy-hindi-typing.sh"

    # Install binary symlink
    ln -sf "${CANONICAL_APP_DIR}/easy-hindi-typing.sh" "${bin_dir}/easy-hindi-typing"
    log_ok "Launcher link installed at: ${bin_dir}/easy-hindi-typing"

    # Install icon
    if [ -f "${CANONICAL_APP_DIR}/icon.svg" ]; then
        cp -f "${CANONICAL_APP_DIR}/icon.svg" "${icons_dir}/easy-hindi-typing.svg" 2>/dev/null || true
        cp -f "${CANONICAL_APP_DIR}/icon.svg" "${icons_fallback}/easy-hindi-typing.svg" 2>/dev/null || true
        log_ok "Icon installed to scalable icon themes"
    fi

    local desktop_path="${apps_dir}/easy-hindi-typing.desktop"
    local exec_cmd="${bin_dir}/easy-hindi-typing"
    [[ "$exec_cmd" == *" "* ]] && exec_cmd="\"${exec_cmd}\""
    cat > "${desktop_path}" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Easy Hindi Typing
GenericName=Hinglish to Hindi Offline Typing
Comment=100% Offline Hinglish to Hindi Typing App with Word Suggestions
Exec=${exec_cmd}
Icon=easy-hindi-typing
Terminal=false
Categories=Utility;TextEditor;Office;
Keywords=hindi;hinglish;typing;devanagari;transliteration;
StartupNotify=true
EOF

    chmod 644 "${desktop_path}"
    if [ "${EUID:-$(id -u)}" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
        chown -R "${TARGET_USER}:${TARGET_GROUP}" "${CANONICAL_APP_DIR}" "${bin_dir}/easy-hindi-typing" "${desktop_path}" 2>/dev/null || true
        chown "${TARGET_USER}:${TARGET_GROUP}" "${icons_dir}/easy-hindi-typing.svg" "${icons_fallback}/easy-hindi-typing.svg" 2>/dev/null || true
        for parent_dir in "${TARGET_HOME}/.local" "${TARGET_HOME}/.local/share" "${bin_dir}" "${apps_dir}" "${icons_dir}" "${icons_fallback}" "${TARGET_HOME}/.local/share/dev-setups"; do
            [ -d "$parent_dir" ] && chown "${TARGET_USER}:${TARGET_GROUP}" "$parent_dir" 2>/dev/null || true
        done
    fi
    log_ok "Desktop entry installed at: ${desktop_path}"
    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database "${apps_dir}" >/dev/null 2>&1 || true
    fi
}

uninstall_desktop_entry() {
    log_info "Uninstalling Easy Hindi Typing desktop launcher and shortcuts..."
    local bin_dir="${TARGET_HOME}/.local/bin"
    local apps_dir="${TARGET_HOME}/.local/share/applications"
    local icons_dir="${TARGET_HOME}/.local/share/icons/hicolor/scalable/apps"
    local icons_fallback="${TARGET_HOME}/.local/share/icons"

    stop_server

    rm -f "${bin_dir}/easy-hindi-typing"
    rm -f "${apps_dir}/easy-hindi-typing.desktop"
    rm -f "${icons_dir}/easy-hindi-typing.svg"
    rm -f "${icons_fallback}/easy-hindi-typing.svg"
    rm -f "${PID_FILE}" "${LOG_FILE}"
    rm -rf "${CANONICAL_APP_DIR}"

    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database "${apps_dir}" >/dev/null 2>&1 || true
    fi
    log_ok "Desktop launcher and shortcuts removed successfully."
}

# Main Command Dispatch
case "${1:-start}" in
    start|"")
        start_server
        ;;
    foreground|run)
        python3 "${SERVER_PY}" --port "${PORT}" --web-dir "${APP_DIR}"
        ;;
    stop)
        stop_server
        ;;
    restart)
        stop_server
        sleep 0.5
        start_server
        ;;
    status|--status|-s)
        check_status
        ;;
    --install|-i|--install-desktop|install-desktop)
        install_desktop_entry
        ;;
    --uninstall-desktop|uninstall|--uninstall|-u)
        uninstall_desktop_entry
        ;;
    --help|-h|help)
        echo "Usage: $0 [start|foreground|stop|restart|--status|--install|--uninstall]"
        echo ""
        echo "Commands:"
        echo "  start              Start server in background and open default browser (default)"
        echo "  foreground         Run server in foreground with live console logs"
        echo "  stop               Stop running background server"
        echo "  restart            Restart server"
        echo "  --status, status   Check if server is active"
        echo "  --install, -i      Install desktop menu launcher and user-local files"
        echo "  --uninstall, -u    Stop server and remove desktop shortcuts and launcher"
        echo "  --help, -h         Show this help manual"
        ;;
    *)
        log_err "Unknown command: $1. Run with --help for usage."
        exit 1
        ;;
esac
