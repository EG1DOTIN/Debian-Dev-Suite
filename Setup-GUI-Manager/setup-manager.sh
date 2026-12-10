#!/usr/bin/env bash
#
# setup-manager.sh — CLI Manager & Launcher for Debian Dev Suite Manager GUI
# Part of the Debian Dev Suite
#
# Features:
#   - Rootless GUI launch: ./setup-manager.sh or debian-dev-manager
#   - Desktop icon & menu integration: ~/Desktop shortcut, .desktop menu entry, icon & CLI wrapper
#   - 1-Click Safe Updater: ./setup-manager.sh --update (fast-forward git pull + venv sync)
#   - Automated dependency audit: checks Python3, PySide6 (Qt6), Display server
#   - Clean uninstallation: safely reverts shortcuts and system symlinks
#
# Usage:
#   ./setup-manager.sh                     # Launch GUI Manager
#   ./setup-manager.sh --desktop-icon      # Create/refresh clickable shortcut icon on Desktop
#   ./setup-manager.sh --update            # Pull latest updates safely (fast-forward + sync)
#   ./setup-manager.sh --status            # Non-root health and dependency check
#   sudo ./setup-manager.sh --install      # Install system menu, Desktop icon & global command
#   sudo ./setup-manager.sh --uninstall    # Remove shortcuts, Desktop icon and symlinks
#   ./setup-manager.sh --help              # Show usage
#

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SUITE_VERSION="$(cat "${REPO_ROOT}/VERSION" 2>/dev/null || cat "${SCRIPT_DIR}/VERSION" 2>/dev/null || echo "1.0.0")"
if [ -n "${PKEXEC_UID:-}" ]; then
    TARGET_USER="$(getent passwd "$PKEXEC_UID" 2>/dev/null | cut -d: -f1 || echo "${SUDO_USER:-${USER:-$(id -un)}}")"
else
    TARGET_USER="${SUDO_USER:-${USER:-$(id -un)}}"
fi
TARGET_GROUP="$(id -gn "$TARGET_USER" 2>/dev/null || echo "$TARGET_USER")"
TARGET_HOME="$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || true)"
[ -n "$TARGET_HOME" ] || TARGET_HOME="${HOME:-/home/$TARGET_USER}"
VENV_DIR="${REPO_ROOT}/.venv"
VENV_PYTHON="${VENV_DIR}/bin/python3"

BOLD=$'\033[1m'
GREEN=$'\033[0;32m'
CYAN=$'\033[0;36m'
YELLOW=$'\033[1;33m'
RED=$'\033[0;31m'
RESET=$'\033[0m'

log_info()    { echo -e "  [${CYAN}ℹ${RESET}] ${BOLD}$1${RESET} : $2"; }
log_ok()      { echo -e "  [${GREEN}✔${RESET}] ${BOLD}$1${RESET} : $2"; }
log_warn()    { echo -e "  [${YELLOW}⚠${RESET}] ${YELLOW}${BOLD}$1${RESET} : $2"; }
log_err()     { echo -e "  [${RED}✖${RESET}] ${RED}${BOLD}$1${RESET} : $2"; }

show_help() {
    cat << EOF
${BOLD}Debian Dev Suite GUI Manager — Command Line Interface${RESET}

${BOLD}Usage:${RESET}
  $0 [OPTION]

${BOLD}Options:${RESET}
  (no arguments), --launch, -l   Launch Debian Dev Suite Manager GUI (auto-initializes .venv)
  --status, -s                   Check GUI dependencies, Python bindings & desktop integration
  --desktop-icon                 Create clickable shortcut icon on Desktop (~/Desktop)
  --remove-desktop-icon          Remove Desktop shortcut icon cleanly
  --update                       Pull latest fast-forward suite updates & sync .venv/shortcuts
  --check-update                 Check if upstream updates exist without modifying local files
  --create-venv, --venv          Explicitly create or refresh isolated Python virtual environment (.venv)
  --install, -i                  Install app menu shortcut, Desktop icon & 'debian-dev-manager' command
  --uninstall, -u                Remove desktop shortcuts, Desktop icon & symlinks
  --help, -h                     Display this help message

${BOLD}Examples:${RESET}
  ./setup-manager.sh                     # Open the GUI Control Center (auto-prepares .venv)
  ./setup-manager.sh --desktop-icon      # Put a clickable launch icon right on your Desktop
  ./setup-manager.sh --update            # Check & apply latest Debian Dev Suite updates
  ./setup-manager.sh --status            # Check dependencies without root
  ./setup-manager.sh --install           # Rootless install (~/.local/bin + app menu + Desktop)
  sudo ./setup-manager.sh --install      # System-wide install (/usr/local/bin + /usr/share)
  sudo ./setup-manager.sh --uninstall    # Remove desktop integration cleanly
EOF
}

run_as_target_user() {
    if [ "${EUID:-$(id -u)}" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
        if command -v runuser >/dev/null 2>&1; then
            HOME="$TARGET_HOME" runuser -u "$TARGET_USER" -- "$@"
        else
            HOME="$TARGET_HOME" su -s /bin/bash "$TARGET_USER" -c "$(printf '%q ' "$@")"
        fi
    else
        "$@"
    fi
}

resolve_desktop_dir() {
    local desk=""
    if command -v xdg-user-dir >/dev/null 2>&1; then
        desk=$(run_as_target_user xdg-user-dir DESKTOP 2>/dev/null || true)
    fi
    if [ -n "$desk" ] && [ "$desk" != "$TARGET_HOME" ]; then
        echo "$desk"
    else
        echo "${TARGET_HOME}/Desktop"
    fi
}

install_desktop_icon() {
    local desk_dir
    desk_dir="$(resolve_desktop_dir)"
    local desk_file="${desk_dir}/debian-dev-manager.desktop"
    local mgr_exec="${REPO_ROOT}/manager.sh"
    [ -x "$mgr_exec" ] || mgr_exec="${SCRIPT_DIR}/setup-manager.sh"
    local icon_file="${SCRIPT_DIR}/debian-dev-suite.svg"
    [ -f "$icon_file" ] || icon_file="${SCRIPT_DIR}/debian-dev-manager.svg"

    run_as_target_user mkdir -p "$desk_dir"
    if [ -f "$desk_file" ]; then
        cp -p "$desk_file" "${desk_file}.bak.$(date +%F_%H%M%S)"
    fi

    cat << DESK > "$desk_file"
[Desktop Entry]
Version=1.0
Type=Application
Name=Debian Dev Suite Manager
GenericName=System & Development Setup Control Center
Comment=Visual Control Center for Debian Dev Suite (${SUITE_VERSION}): manage modules, terminal & updates
Exec="${mgr_exec}"
Path=${REPO_ROOT}
Icon=${icon_file}
Terminal=false
Categories=Development;System;Settings;
StartupNotify=true
StartupWMClass=debian-dev-manager
DESK
    chmod 755 "$desk_file"
    if [ "${EUID:-$(id -u)}" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
        chown "${TARGET_USER}:${TARGET_GROUP}" "$desk_file" 2>/dev/null || true
    fi

    # Mark trusted for XFCE / GNOME desktops so double-click launches directly without warning prompts
    if command -v gio >/dev/null 2>&1; then
        run_as_target_user gio set "$desk_file" metadata::trusted true >/dev/null 2>&1 || true
    fi

    log_ok "Desktop Icon" "Created clickable shortcut at ${desk_file}"
}

remove_desktop_icon() {
    local desk_dir
    desk_dir="$(resolve_desktop_dir)"
    local desk_file="${desk_dir}/debian-dev-manager.desktop"
    if [ -f "$desk_file" ]; then
        rm -f "$desk_file"
        log_ok "Desktop Icon" "Removed shortcut at ${desk_file}"
    else
        log_info "Desktop Icon" "No shortcut present at ${desk_file}"
    fi
}

ensure_venv() {
    # If the venv exists and PySide6 runs cleanly, return immediately
    if [ -x "$VENV_PYTHON" ] && "$VENV_PYTHON" -c "import PySide6.QtWidgets" >/dev/null 2>&1; then
        return 0
    fi

    echo -e "${BOLD}${CYAN}Setting up shared Python virtual environment (.venv) at repository root...${RESET}"

    # Create .venv if it doesn't exist
    if [ ! -x "$VENV_PYTHON" ]; then
        echo -e "  [${CYAN}ℹ${RESET}] Initializing virtualenv in: ${BOLD}${VENV_DIR}${RESET}"
        # Use --system-site-packages so if python3-pyside6 is present on system, it links with 0s overhead
        if python3 -m venv --system-site-packages "$VENV_DIR" 2>/dev/null; then
            echo -e "  [${GREEN}✔${RESET}] Virtualenv created successfully."
        elif python3 -m venv "$VENV_DIR" 2>/dev/null; then
            echo -e "  [${GREEN}✔${RESET}] Clean virtualenv created successfully."
        else
            echo -e "${RED}ERROR: Failed to create virtual environment. Please install python3-venv (sudo apt install python3-venv).${RESET}" >&2
            exit 1
        fi
    fi

    # Verify PySide6 is working inside the venv; if not, install it into .venv
    if ! "$VENV_PYTHON" -c "import PySide6.QtWidgets" >/dev/null 2>&1; then
        echo -e "  [${CYAN}ℹ${RESET}] Installing PySide6 into isolated .venv (no root required)..."
        if command -v uv >/dev/null 2>&1; then
            uv pip install --python "$VENV_PYTHON" PySide6
        elif [ -x "${TARGET_HOME}/.local/bin/uv" ]; then
            "${TARGET_HOME}/.local/bin/uv" pip install --python "$VENV_PYTHON" PySide6
        elif [ -x "$VENV_DIR/bin/pip" ]; then
            "$VENV_DIR/bin/pip" install --upgrade pip >/dev/null 2>&1 || true
            "$VENV_DIR/bin/pip" install PySide6
        else
            echo -e "  [${YELLOW}⚠${RESET}] Bootstrapping pip into .venv via ensurepip..."
            "$VENV_PYTHON" -m ensurepip --default-pip >/dev/null 2>&1 || true
            if [ -x "$VENV_DIR/bin/pip" ]; then
                "$VENV_DIR/bin/pip" install PySide6
            else
                echo -e "${RED}ERROR: Neither pip nor uv is available to install PySide6 into .venv.${RESET}" >&2
                exit 1
            fi
        fi
    fi

    # Fix ownership if running under sudo
    if [ -n "${SUDO_USER:-}" ] && [ "$EUID" -eq 0 ]; then
        chown -R "$TARGET_USER:$TARGET_GROUP" "$VENV_DIR" 2>/dev/null || true
    fi

    if "$VENV_PYTHON" -c "import PySide6.QtWidgets" >/dev/null 2>&1; then
        echo -e "  [${GREEN}✔${RESET}] ${BOLD}PySide6 active in isolated virtual environment!${RESET}"
    else
        echo -e "${RED}${BOLD}✖ Failed to verify PySide6 in .venv.${RESET}" >&2
        exit 1
    fi
}

check_status() {
    echo -e "${BOLD}${CYAN}==================================================================${RESET}"
    echo -e "${BOLD}     Debian Dev Suite GUI Manager (v${SUITE_VERSION}) — Diagnostic Health Check       ${RESET}"
    echo -e "${BOLD}${CYAN}==================================================================${RESET}"
    echo

    # 1. Python 3
    if command -v python3 >/dev/null 2>&1; then
        PY_VER=$(python3 --version 2>&1 | awk '{print $2}')
        log_ok "Python Interpreter" "Python 3 ($PY_VER) available"
    else
        log_err "Python Interpreter" "python3 is not installed"
    fi

    # 2. Isolated Virtual Environment (.venv)
    if [ -x "$VENV_PYTHON" ] && "$VENV_PYTHON" -c "import PySide6.QtWidgets" >/dev/null 2>&1; then
        VENV_PY_VER=$("$VENV_PYTHON" --version 2>&1 | awk '{print $2}')
        log_ok "Virtual Environment" "Active isolated .venv ($VENV_PY_VER) at ${VENV_DIR}"
    elif [ -d "$VENV_DIR" ]; then
        log_warn "Virtual Environment" ".venv exists at ${VENV_DIR} but PySide6 is not ready (run: $0 --create-venv)"
    else
        log_info "Virtual Environment" "Not initialized yet (run: $0 --create-venv, or auto-created on launch)"
    fi

    # 3. PySide6 (Official Qt6 for Python)
    if [ -x "$VENV_PYTHON" ] && "$VENV_PYTHON" -c "import PySide6.QtWidgets" 2>/dev/null; then
        PYSIDE_VER=$("$VENV_PYTHON" -c "import PySide6; print(PySide6.__version__)" 2>/dev/null || echo "active")
        log_ok "GUI Toolkit" "PySide6 (Qt6 - Official LGPLv3, v$PYSIDE_VER) ready in .venv"
    elif python3 -c "import PySide6.QtWidgets" 2>/dev/null; then
        PYSIDE_VER=$(python3 -c "import PySide6; print(PySide6.__version__)" 2>/dev/null || echo "active")
        log_ok "GUI Toolkit" "PySide6 (Qt6 - Official LGPLv3, v$PYSIDE_VER) available in system Python"
    else
        log_warn "GUI Toolkit" "PySide6 not yet installed (will auto-install into .venv on launch)"
    fi

    # 4. Display Server
    if [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; then
        log_ok "Display Server" "Active display session (${DISPLAY:-${WAYLAND_DISPLAY:-unknown}})"
    else
        log_warn "Display Server" "No graphical display detected (DISPLAY unset). GUI requires X11 or Wayland."
    fi

    # 5. Desktop Menu Entry & Desktop Shortcut Icon
    if [ -f "/usr/share/applications/debian-dev-manager.desktop" ] || [ -f "${TARGET_HOME}/.local/share/applications/debian-dev-manager.desktop" ]; then
        log_ok "App Menu Entry" "Installed in system application menu"
    else
        log_info "App Menu Entry" "Not installed (run: $0 --install)"
    fi

    local desk_file
    desk_file="$(resolve_desktop_dir)/debian-dev-manager.desktop"
    if [ -f "$desk_file" ]; then
        log_ok "Desktop Icon" "Active on Desktop (${desk_file})"
    else
        log_info "Desktop Icon" "Not on Desktop (run: $0 --desktop-icon)"
    fi

    # 6. Global Command Symlink
    if [ -x "/usr/local/bin/debian-dev-manager" ] || [ -x "${TARGET_HOME}/.local/bin/debian-dev-manager" ]; then
        log_ok "Global Command" "Active ('debian-dev-manager' executable from any shell)"
    else
        log_info "Global Command" "Not installed in /usr/local/bin"
    fi

    # 7. Privilege Escalator (pkexec / sudo)
    if command -v pkexec >/dev/null 2>&1; then
        log_ok "Privilege Escalation" "pkexec available for native graphical root prompts"
    elif command -v sudo >/dev/null 2>&1; then
        log_info "Privilege Escalation" "sudo available"
    else
        log_warn "Privilege Escalation" "Neither pkexec nor sudo found"
    fi

    echo
    echo -e "${BOLD}${CYAN}==================================================================${RESET}"
}

do_install() {
    echo -e "${BOLD}${CYAN}Installing Debian Dev Suite Manager Desktop Integration...${RESET}"

    # Ensure isolated venv is prepared
    ensure_venv

    if [ "$EUID" -eq 0 ]; then
        # System-wide installation (requires root)
        echo "Installing system-wide (/usr/local/bin and /usr/share/applications)..."
        mkdir -p /usr/share/icons/hicolor/scalable/apps
        cp -f "${SCRIPT_DIR}/debian-dev-suite.svg" /usr/share/icons/hicolor/scalable/apps/debian-dev-suite.svg 2>/dev/null || cp -f "${SCRIPT_DIR}/debian-dev-manager.svg" /usr/share/icons/hicolor/scalable/apps/debian-dev-suite.svg
        cp -f "${SCRIPT_DIR}/debian-dev-suite.svg" /usr/share/icons/hicolor/scalable/apps/debian-dev-manager.svg 2>/dev/null || true
        chmod 644 /usr/share/icons/hicolor/scalable/apps/debian-dev-*.svg 2>/dev/null || true

        mkdir -p /usr/share/applications
        [ -f /usr/share/applications/debian-dev-manager.desktop ] && cp -p /usr/share/applications/debian-dev-manager.desktop "/usr/share/applications/debian-dev-manager.desktop.bak.$(date +%F_%H%M%S)"
        [ -f /usr/local/bin/debian-dev-manager ] && cp -p /usr/local/bin/debian-dev-manager "/usr/local/bin/debian-dev-manager.bak.$(date +%F_%H%M%S)"
        python3 - "${SCRIPT_DIR}/debian-dev-manager.desktop" "/usr/share/applications/debian-dev-manager.desktop" "/usr/local/bin/debian-dev-manager" << 'PYEOF'
import sys
src, dst, exe = sys.argv[1], sys.argv[2], sys.argv[3]
with open(src, "r", encoding="utf-8") as f:
    text = f.read()
with open(dst, "w", encoding="utf-8") as f:
    f.write(text.replace("Exec=debian-dev-manager", f"Exec={exe}"))
PYEOF
        chmod 644 /usr/share/applications/debian-dev-manager.desktop

        cat << WRAPPER > /usr/local/bin/debian-dev-manager
#!/usr/bin/env bash
APP_SH="$(printf '%q' "${SCRIPT_DIR}/setup-manager.sh")"
eval "APP_SH_UNQUOTED=\$APP_SH"
if [ -x "\$APP_SH_UNQUOTED" ]; then
    exec "\$APP_SH_UNQUOTED" "\$@"
else
    echo "ERROR: Could not locate setup-manager.sh at \$APP_SH_UNQUOTED" >&2
    exit 1
fi
WRAPPER
        chmod 755 /usr/local/bin/debian-dev-manager

        if command -v update-desktop-database >/dev/null 2>&1; then update-desktop-database /usr/share/applications >/dev/null 2>&1 || true; fi
        if command -v gtk-update-icon-cache >/dev/null 2>&1; then gtk-update-icon-cache -q /usr/share/icons/hicolor >/dev/null 2>&1 || true; fi
    else
        # 100% Rootless User-Space Installation (~/.local/bin and ~/.local/share/applications)
        echo "Installing in user-space (0 root privileges required)..."
        local user_icon_dir="${TARGET_HOME}/.local/share/icons/hicolor/scalable/apps"
        local user_app_dir="${TARGET_HOME}/.local/share/applications"
        local user_bin_dir="${TARGET_HOME}/.local/bin"

        mkdir -p "$user_icon_dir" "$user_app_dir" "$user_bin_dir"
        cp -f "${SCRIPT_DIR}/debian-dev-suite.svg" "${user_icon_dir}/debian-dev-suite.svg" 2>/dev/null || cp -f "${SCRIPT_DIR}/debian-dev-manager.svg" "${user_icon_dir}/debian-dev-suite.svg"
        cp -f "${SCRIPT_DIR}/debian-dev-suite.svg" "${user_icon_dir}/debian-dev-manager.svg" 2>/dev/null || true
        chmod 644 "${user_icon_dir}"/debian-dev-*.svg 2>/dev/null || true

        python3 - "${SCRIPT_DIR}/debian-dev-manager.desktop" "${user_app_dir}/debian-dev-manager.desktop" "${user_bin_dir}/debian-dev-manager" << 'PYEOF'
import sys
src, dst, exe = sys.argv[1], sys.argv[2], sys.argv[3]
with open(src, "r", encoding="utf-8") as f:
    text = f.read()
with open(dst, "w", encoding="utf-8") as f:
    f.write(text.replace("Exec=debian-dev-manager", f"Exec={exe}"))
PYEOF
        chmod 644 "${user_app_dir}/debian-dev-manager.desktop"

        cat << WRAPPER > "${user_bin_dir}/debian-dev-manager"
#!/usr/bin/env bash
APP_SH="$(printf '%q' "${SCRIPT_DIR}/setup-manager.sh")"
eval "APP_SH_UNQUOTED=\$APP_SH"
if [ -x "\$APP_SH_UNQUOTED" ]; then
    exec "\$APP_SH_UNQUOTED" "\$@"
else
    echo "ERROR: Could not locate setup-manager.sh at \$APP_SH_UNQUOTED" >&2
    exit 1
fi
WRAPPER
        chmod 755 "${user_bin_dir}/debian-dev-manager"

        if command -v update-desktop-database >/dev/null 2>&1; then update-desktop-database "${user_app_dir}" >/dev/null 2>&1 || true; fi
        if [[ ":${PATH}:" != *":${user_bin_dir}:"* ]]; then
            log_warn "PATH Notice" "${user_bin_dir} is not currently in your PATH. Add it to ~/.bashrc to run 'debian-dev-manager' from anywhere."
        fi
    fi

    # Install clickable Desktop shortcut icon if Desktop dir exists or can be created cleanly
    install_desktop_icon

    echo -e "${GREEN}${BOLD}✔ Successfully installed Debian Dev Suite Manager!${RESET}"
    echo "  - Desktop application menu: 'Debian Dev Suite Manager'"
    echo "  - Desktop shortcut icon:    '$(resolve_desktop_dir)/debian-dev-manager.desktop'"
    echo "  - Command:                  'debian-dev-manager'"
}

do_uninstall() {
    echo -e "${YELLOW}Removing Debian Dev Suite Manager integration...${RESET}"

    if [ "$EUID" -eq 0 ]; then
        rm -f /usr/share/applications/debian-dev-manager.desktop
        rm -f /usr/share/icons/hicolor/scalable/apps/debian-dev-manager.svg /usr/share/icons/hicolor/scalable/apps/debian-dev-suite.svg
        rm -f /usr/local/bin/debian-dev-manager
        if command -v update-desktop-database >/dev/null 2>&1; then
            update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
        fi
    elif [ -f /usr/share/applications/debian-dev-manager.desktop ] || [ -f /usr/local/bin/debian-dev-manager ]; then
        log_warn "System Integration" "System-wide files exist in /usr/share or /usr/local/bin; run with sudo to remove them."
    fi

    rm -f "${TARGET_HOME}/.local/share/applications/debian-dev-manager.desktop"
    rm -f "${TARGET_HOME}/.local/share/icons/hicolor/scalable/apps/debian-dev-manager.svg" "${TARGET_HOME}/.local/share/icons/hicolor/scalable/apps/debian-dev-suite.svg"
    rm -f "${TARGET_HOME}/.local/bin/debian-dev-manager"
    remove_desktop_icon
    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database "${TARGET_HOME}/.local/share/applications" >/dev/null 2>&1 || true
    fi

    echo -e "${GREEN}${BOLD}✔ Uninstallation complete. Removed desktop shortcuts, Desktop icon, and symlinks.${RESET}"
}

do_update() {
    local check_only="${1:-0}"
    echo -e "${BOLD}${CYAN}==================================================================${RESET}"
    echo -e "${BOLD}  Debian Dev Suite — 1-Click Local Updater (Current: v${SUITE_VERSION})  ${RESET}"
    echo -e "${BOLD}${CYAN}==================================================================${RESET}"

    if ! command -v git >/dev/null 2>&1; then
        log_err "Git Missing" "Install git first (sudo apt install git) to use 1-click updates."
        return 1
    fi

    if ! run_as_target_user git -C "$REPO_ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        log_err "Not a Git Repo" "${REPO_ROOT} is not a git clone; clone from GitHub to enable 1-click updates."
        return 1
    fi

    local origin_url
    origin_url=$(run_as_target_user git -C "$REPO_ROOT" remote get-url origin 2>/dev/null || true)
    if [ -z "$origin_url" ]; then
        log_warn "Remote Missing" "No 'origin' git remote configured."
        return 1
    fi

    local branch
    branch=$(run_as_target_user git -C "$REPO_ROOT" branch --show-current 2>/dev/null || echo "main")
    log_info "Repository" "${origin_url} (branch: ${branch})"

    local pull_source="origin"
    local fetch_ok=0
    if run_as_target_user env GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND="${GIT_SSH_COMMAND:-ssh -o BatchMode=yes -o ConnectTimeout=8}" \
        git -C "$REPO_ROOT" fetch --tags origin >/dev/null 2>&1; then
        fetch_ok=1
    elif [[ "$origin_url" =~ ^git@github\.com:(.+)$ ]]; then
        local https_url="https://github.com/${BASH_REMATCH[1]}"
        log_info "SSH Locked" "Using read-only HTTPS fallback (${https_url})..."
        if run_as_target_user env GIT_TERMINAL_PROMPT=0 \
            git -C "$REPO_ROOT" fetch --tags "$https_url" "+refs/heads/${branch}:refs/remotes/origin/${branch}" "+refs/heads/main:refs/remotes/origin/main" >/dev/null 2>&1 || \
           run_as_target_user env GIT_TERMINAL_PROMPT=0 \
            git -C "$REPO_ROOT" fetch --tags "$https_url" "+refs/heads/main:refs/remotes/origin/main" >/dev/null 2>&1; then
            pull_source="$https_url"
            fetch_ok=1
        fi
    fi

    if [ "$fetch_ok" -ne 1 ]; then
        log_err "Fetch Failed" "Could not reach remote (SSH key locked or offline). Run 'ssh-add' or check internet."
        return 1
    fi

    local upstream=""
    upstream=$(run_as_target_user git -C "$REPO_ROOT" rev-parse --abbrev-ref --symbolic-full-name '@{u}' 2>/dev/null || true)
    if [ -z "$upstream" ]; then
        if run_as_target_user git -C "$REPO_ROOT" show-ref --verify --quiet "refs/remotes/origin/${branch}"; then
            upstream="origin/${branch}"
        elif run_as_target_user git -C "$REPO_ROOT" show-ref --verify --quiet "refs/remotes/origin/main"; then
            upstream="origin/main"
        fi
    fi

    if [ -z "$upstream" ]; then
        log_warn "Upstream" "No matching remote tracking branch found for '${branch}'."
        return 0
    fi

    local behind
    behind=$(run_as_target_user git -C "$REPO_ROOT" rev-list --count "HEAD..${upstream}" 2>/dev/null || echo "0")
    local ahead
    ahead=$(run_as_target_user git -C "$REPO_ROOT" rev-list --count "${upstream}..HEAD" 2>/dev/null || echo "0")

    if [ "$behind" -eq 0 ]; then
        log_ok "Up To Date" "Debian Dev Suite is on the latest commit of '${upstream}' (v${SUITE_VERSION})."
        [ "$ahead" -gt 0 ] && log_info "Local Commits" "Your branch has ${ahead} local commit(s) ahead of ${upstream}."
        return 0
    fi

    log_info "Updates Found" "${behind} new commit(s) available on ${upstream}:"
    run_as_target_user git -C "$REPO_ROOT" log --oneline -n 8 "HEAD..${upstream}" || true
    echo

    if [ "$check_only" -eq 1 ]; then
        log_info "Next Step" "Run './manager.sh --update' (or click Update in GUI Manager) to install updates."
        return 0
    fi

    if [ -n "$(run_as_target_user git -C "$REPO_ROOT" status --porcelain --untracked-files=no 2>/dev/null || true)" ]; then
        log_err "Local Changes" "Tracked files have uncommitted edits. Commit or stash them before updating safely."
        return 1
    fi

    if ! run_as_target_user env GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND="${GIT_SSH_COMMAND:-ssh -o BatchMode=yes -o ConnectTimeout=8}" \
        git -C "$REPO_ROOT" pull --ff-only "$pull_source" "${upstream#origin/}" 2>&1; then
        log_err "Pull Blocked" "Fast-forward merge failed (branch diverged). Resolve manually with git pull --rebase."
        return 1
    fi

    local new_ver
    new_ver=$(cat "${REPO_ROOT}/VERSION" 2>/dev/null || echo "$SUITE_VERSION")
    ensure_venv

    # Refresh desktop shortcut if user already installed it
    local desk_file
    desk_file="$(resolve_desktop_dir)/debian-dev-manager.desktop"
    if [ -f "$desk_file" ]; then
        install_desktop_icon
    fi

    # Restart active user-space battery monitor daemon so code updates take effect immediately
    if pgrep -f "Setup-Battery-Monitor/main\.py.*--daemon|battery-monitor --daemon" >/dev/null 2>&1; then
        if [ -x "${REPO_ROOT}/Setup-Battery-Monitor/setup-battery-monitor.sh" ]; then
            run_as_target_user "${REPO_ROOT}/Setup-Battery-Monitor/setup-battery-monitor.sh" --restart >/dev/null 2>&1 || true
            log_ok "Battery Monitor" "Restarted background daemon with updated suite code."
        fi
    fi

    echo
    log_ok "Suite Updated" "Updated cleanly from v${SUITE_VERSION} -> v${new_ver} (${behind} commit(s) applied)."
    log_info "Note" "Re-open Debian Dev Suite Manager if UI Python files changed to load the latest interface."
}

do_launch() {
    ensure_venv
    chmod +x "${SCRIPT_DIR}/main.py"
    exec "$VENV_PYTHON" "${SCRIPT_DIR}/main.py" "$@"
}

case "${1:-}" in
    --status|-s|status)
        check_status
        ;;
    --desktop-icon|desktop-icon)
        install_desktop_icon
        ;;
    --remove-desktop-icon|remove-desktop-icon)
        remove_desktop_icon
        ;;
    --update|update)
        do_update 0
        ;;
    --check-update|check-update)
        do_update 1
        ;;
    --create-venv|--venv|venv)
        ensure_venv
        ;;
    --install|-i|install)
        do_install
        ;;
    --uninstall|-u|uninstall)
        do_uninstall
        ;;
    --help|-h|help)
        show_help
        ;;
    --launch|-l|launch|"")
        [ $# -gt 0 ] && shift
        do_launch "$@"
        ;;
    *)
        echo -e "${RED}Unknown option: $1${RESET}"
        show_help
        exit 1
        ;;
esac
