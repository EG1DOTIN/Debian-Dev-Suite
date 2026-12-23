#!/usr/bin/env bash
#
# setup-dev-tools.sh
#
# High-Performance, Ultra-Lightweight, 0-Telemetry Developer Tools Suite
# Supported OS: Debian 11/12, MX Linux, antiX, Ubuntu, Linux Mint, Devuan
#
# Components:
#   [1] Modern CLI PowerTools (ripgrep, fzf, bat, eza, zoxide)
#   [2] Git Workflow & LazyGit TUI (lazygit, delta, optimized config)
#   [3] Developer Runtimes (uv for Python, fnm for Node.js, C/C++ toolchain)
#   [4] Lightweight Containers (Docker Engine / Podman + lazydocker)
#   [5] Local AI Developer Copilot (terminal 'ai' helper connected to llama.cpp)
#
# Usage:
#   ./setup-dev-tools.sh --install       # Interactive component selector
#   ./setup-dev-tools.sh --all           # Install all 5 components non-interactively
#   ./setup-dev-tools.sh --cli           # Install CLI PowerTools only
#   ./setup-dev-tools.sh --git           # Install Git & LazyGit only
#   ./setup-dev-tools.sh --runtimes      # Install Dev Runtimes only
#   ./setup-dev-tools.sh --docker        # Install Docker/Containers only
#   ./setup-dev-tools.sh --ai            # Install Local AI Copilot CLI only
#   ./setup-dev-tools.sh --status        # Show status of all components
#   ./setup-dev-tools.sh --uninstall     # Clean uninstaller
#   ./setup-dev-tools.sh --help          # Show help
#

set -euo pipefail

# ---------------------------------------------------------------------------
# Security & Least-Privilege Guardrail
# ---------------------------------------------------------------------------
# Developer runtimes (uv, fnm, lazygit, eza, zoxide) belong strictly in user-space
# (~/.local/bin). Never run this script directly as pure root; the script will
# request sudo permission only when installing system-level APT packages.
if [ "${EUID:-$(id -u)}" -eq 0 ] && [ -z "${SUDO_USER:-}" ] && [ -z "${PKEXEC_UID:-}" ]; then
    echo -e "\033[0;31m✖ [SECURITY ERROR] Do not run this script directly as root!\033[0m"
    echo "  Developer runtimes must be owned and run by your regular user account."
    echo "  Please run: ./setup-dev-tools.sh"
    echo "  The script will request sudo permission only when installing necessary APT packages."
    exit 1
fi

# ---------------------------------------------------------------------------
# Terminal Colors & Styling
# ---------------------------------------------------------------------------
BOLD="\033[1m"
GREEN="\033[0;32m"
CYAN="\033[0;36m"
YELLOW="\033[1;33m"
RED="\033[0;31m"
MAGENTA="\033[0;35m"
RESET="\033[0m"

# ---------------------------------------------------------------------------
# Resolve Real User and Home Directory (Works seamlessly under root/sudo or normal user)
# ---------------------------------------------------------------------------
if [ "${EUID:-$(id -u)}" -eq 0 ] && [ -n "${PKEXEC_UID:-}" ]; then
    TARGET_USER="$(getent passwd "$PKEXEC_UID" 2>/dev/null | cut -d: -f1 || echo "${SUDO_USER:-${USER:-$(id -un)}}")"
elif [ "${EUID:-$(id -u)}" -eq 0 ] && [ -n "${SUDO_USER:-}" ]; then
    TARGET_USER="$SUDO_USER"
else
    TARGET_USER="${USER:-$(id -un)}"
fi

TARGET_GROUP="$(id -gn "$TARGET_USER" 2>/dev/null || echo "$TARGET_USER")"
TARGET_HOME="$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || true)"
[ -n "$TARGET_HOME" ] || TARGET_HOME="${HOME:-/home/$TARGET_USER}"

LOCAL_BIN="${TARGET_HOME}/.local/bin"
BASHRC="${TARGET_HOME}/.bashrc"
ENV_MARKER_START="# >>> Debian-Dev-Suite: Dev-Tools >>>"
ENV_MARKER_END="# <<< Debian-Dev-Suite: Dev-Tools <<<"
ASSUME_YES=false

run_as_target_user() {
    if [ "${EUID:-$(id -u)}" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
        sudo -u "$TARGET_USER" env HOME="$TARGET_HOME" "$@"
    else
        env HOME="$TARGET_HOME" "$@"
    fi
}

fix_user_ownership() {
    if [ "${EUID:-$(id -u)}" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
        # Never chown -R ~/.local — that corrupts rootless Podman subuid user-namespace mappings.
        for path in \
            "${TARGET_HOME}/.local" \
            "${TARGET_HOME}/.local/share" \
            "${LOCAL_BIN}" \
            "${TARGET_HOME}/.local/share/fnm" \
            "$BASHRC"; do
            if [ "$path" = "$LOCAL_BIN" ] || [ "$path" = "${TARGET_HOME}/.local/share/fnm" ]; then
                [ -e "$path" ] && chown -R "${TARGET_USER}:${TARGET_GROUP}" "$path" 2>/dev/null || true
            else
                [ -e "$path" ] && chown "${TARGET_USER}:${TARGET_GROUP}" "$path" 2>/dev/null || true
            fi
        done
    fi
}

_make_target_tmp() {
    local d
    d="$(mktemp -d)"
    chmod 755 "$d"
    if [ "${EUID:-$(id -u)}" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
        chown "${TARGET_USER}:${TARGET_GROUP}" "$d" 2>/dev/null || true
    fi
    printf '%s' "$d"
}

_verify_tarball_sha256() {
    local file_path="$1"
    local file_name="$2"
    local checksums_url="$3"
    if [ -z "$checksums_url" ]; then
        print_warning "No upstream checksum file published for ${file_name}; verifying archive integrity only."
        return 0
    fi
    if ! command -v sha256sum >/dev/null 2>&1; then
        print_warning "sha256sum not available; skipping checksum check for ${file_name}."
        return 0
    fi
    local csum_tmp expected actual
    csum_tmp="$(mktemp)"
    if curl --proto '=https' --tlsv1.2 -fsSL "$checksums_url" -o "$csum_tmp" 2>/dev/null; then
        expected="$(awk -v fname="$file_name" '$2 == fname || $2 == ("*" fname) {print $1; exit}' "$csum_tmp")"
        rm -f "$csum_tmp"
        if [ -n "$expected" ]; then
            actual="$(sha256sum "$file_path" | awk '{print $1}')"
            if [ "$actual" != "$expected" ]; then
                print_error "SHA256 mismatch for ${file_name}! Expected ${expected}, got ${actual}."
                rm -f "$file_path"
                return 1
            fi
            print_success "Verified SHA256 checksum for ${file_name}"
            return 0
        fi
    else
        rm -f "$csum_tmp"
    fi
    print_warning "Checksum entry for ${file_name} not found in upstream manifest."
    return 0
}

_fetch_release_asset_and_checksum() {
    local api_url="$1"
    local asset_regex="$2"
    python3 - "$api_url" "$asset_regex" <<'PYEOF' 2>/dev/null || true
import json, re, sys, urllib.request
api_url, pat = sys.argv[1], sys.argv[2]
req = urllib.request.Request(api_url, headers={"User-Agent": "debian-dev-suite"})
with urllib.request.urlopen(req, timeout=15) as resp:
    data = json.loads(resp.read().decode("utf-8"))
assets = data.get("assets", [])
asset_url = asset_name = csum_url = ""
for a in assets:
    name = a.get("name", "")
    url = a.get("browser_download_url", "")
    if not asset_url and re.search(pat, name):
        asset_url, asset_name = url, name
    if not csum_url and re.search(r"(checksums\.txt|sha256sums(\.txt)?|\.sha256)$", name, re.I):
        if name.lower().endswith(".sha256"):
            continue
        csum_url = url
if asset_url and not csum_url:
    for a in assets:
        if a.get("name", "") == f"{asset_name}.sha256":
            csum_url = a.get("browser_download_url", "")
            break
tag = data.get("tag_name", "")
if asset_url:
    print(f"{asset_url}\t{asset_name}\t{csum_url}\t{tag}")
PYEOF
}

mkdir -p "$LOCAL_BIN" 2>/dev/null || true
if [ "${EUID:-$(id -u)}" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
    chown "${TARGET_USER}:${TARGET_GROUP}" "${TARGET_HOME}/.local" "$LOCAL_BIN" 2>/dev/null || true
fi

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
print_header() {
    echo -e "${BOLD}${CYAN}"
    echo "=================================================================="
    echo "  $1"
    echo "=================================================================="
    echo -e "${RESET}"
}

print_section() {
    echo -e "\n${BOLD}${MAGENTA}==> $1${RESET}"
}

print_success() {
    echo -e "${GREEN}✓ $1${RESET}"
}

print_info() {
    echo -e "${CYAN}ℹ $1${RESET}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${RESET}"
}

# Request explicit sudo permission only when required for system APT packages
request_sudo_permission() {
    local reason="$1"
    if [ "$EUID" -eq 0 ]; then
        return 0
    fi
    print_info "Root privileges required for system packages: ${reason}"
    if ! sudo -v; then
        print_error "Sudo authorization failed or was denied. Cannot install system packages."
        return 1
    fi
}


print_error() {
    echo -e "${RED}✖ $1${RESET}"
}

confirm_prompt() {
    local prompt="$1"
    local default="${2:-n}"
    local reply

    if [ "$ASSUME_YES" = true ]; then
        return 0
    fi
    if [ ! -t 0 ]; then
        [ "$default" = "y" ] && return 0 || return 1
    fi

    if [ "$default" = "y" ]; then
        echo -en "${BOLD}$prompt [Y/n]: ${RESET}"
        read -r reply || reply="y"
        reply="${reply:-y}"
    else
        echo -en "${BOLD}$prompt [y/N]: ${RESET}"
        read -r reply || reply="n"
        reply="${reply:-n}"
    fi

    case "$reply" in
        [Yy]|[Yy][Ee][Ss]) return 0 ;;
        *) return 1 ;;
    esac
}

detect_arch() {
    local raw_arch
    raw_arch=$(uname -m)
    case "$raw_arch" in
        x86_64)  ARCH="x86_64"; DEB_ARCH="amd64" ;;
        aarch64|arm64) ARCH="arm64"; DEB_ARCH="arm64" ;;
        armv7l|armhf)  ARCH="armv7"; DEB_ARCH="armhf" ;;
        *) ARCH="x86_64"; DEB_ARCH="amd64" ;;
    esac
}

# ---------------------------------------------------------------------------
# 1. Component: Modern CLI PowerTools
# ---------------------------------------------------------------------------
install_cli_powertools() {
    print_section "[1/5] Installing Modern CLI PowerTools (ripgrep, fzf, bat, fd, eza, zoxide, xh)"

    print_info "Checking core packages from Debian repositories..."
    local cli_pkgs=(ripgrep fzf bat fd-find curl ca-certificates jq)
    local missing_cli=()
    for p in "${cli_pkgs[@]}"; do
        dpkg -s "$p" >/dev/null 2>&1 || missing_cli+=("$p")
    done
    if [ "${#missing_cli[@]}" -gt 0 ]; then
        request_sudo_permission "CLI utilities (${missing_cli[*]})"
        sudo apt update -y
        sudo apt install -y "${missing_cli[@]}" || true
    fi

    # Handle batcat -> bat symlink on Debian/Ubuntu
    if command -v batcat >/dev/null 2>&1 && [ ! -e "$LOCAL_BIN/bat" ]; then
        ln -s "$(command -v batcat)" "$LOCAL_BIN/bat"
        print_success "Created symlink: $LOCAL_BIN/bat -> batcat"
    fi

    # Handle fdfind -> fd symlink on Debian/Ubuntu (fallback to upstream sharkdp/fd)
    if command -v fdfind >/dev/null 2>&1 && [ ! -e "$LOCAL_BIN/fd" ]; then
        ln -s "$(command -v fdfind)" "$LOCAL_BIN/fd"
        print_success "Created symlink: $LOCAL_BIN/fd -> fdfind"
    elif ! command -v fd >/dev/null 2>&1 && [ ! -x "$LOCAL_BIN/fd" ]; then
        print_info "Installing fd (fast modern find alternative in Rust)..."
        detect_arch
        local fd_target="${ARCH}-unknown-linux-gnu"
        local fd_meta fd_url fd_name fd_csum
        fd_meta=$(_fetch_release_asset_and_checksum "https://api.github.com/repos/sharkdp/fd/releases/latest" "^fd-.*${fd_target}\.tar\.gz$")
        IFS=$'\t' read -r fd_url fd_name fd_csum _ <<< "$fd_meta"
        if [ -n "${fd_url:-}" ]; then
            local fd_tmp
            fd_tmp="$(_make_target_tmp)"
            if curl --proto '=https' --tlsv1.2 -fsSL "$fd_url" -o "${fd_tmp}/${fd_name}" \
                && _verify_tarball_sha256 "${fd_tmp}/${fd_name}" "$fd_name" "${fd_csum:-}" \
                && tar -xzf "${fd_tmp}/${fd_name}" -C "$fd_tmp"; then
                local fd_bin
                fd_bin=$(find "$fd_tmp" -type f -name "fd" | head -n1 || true)
                if [ -n "$fd_bin" ]; then
                    mv "$fd_bin" "$LOCAL_BIN/fd"
                    chmod +x "$LOCAL_BIN/fd"
                    print_success "Installed fd binary to $LOCAL_BIN/fd"
                fi
            fi
            rm -rf "$fd_tmp"
        fi
    else
        print_success "fd is already installed."
    fi

    # Install eza (modern fast ls in Rust)
    if ! command -v eza >/dev/null 2>&1 && [ ! -x "$LOCAL_BIN/eza" ]; then
        print_info "Installing eza (modern Rust alternative to ls)..."
        detect_arch
        local eza_pat="^eza_${ARCH}-unknown-linux-gnu\.tar\.gz$"
        if [ "$ARCH" = "armv7" ]; then
            eza_pat="^eza_arm-unknown-linux-gnueabihf\.tar\.gz$"
        fi
        local eza_meta eza_url eza_name eza_csum
        eza_meta=$(_fetch_release_asset_and_checksum "https://api.github.com/repos/eza-community/eza/releases/latest" "$eza_pat")
        IFS=$'\t' read -r eza_url eza_name eza_csum _ <<< "$eza_meta"
        if [ -n "${eza_url:-}" ]; then
            local eza_tmp
            eza_tmp="$(_make_target_tmp)"
            if curl --proto '=https' --tlsv1.2 -fsSL "$eza_url" -o "${eza_tmp}/${eza_name}" \
                && _verify_tarball_sha256 "${eza_tmp}/${eza_name}" "$eza_name" "${eza_csum:-}" \
                && tar -xzf "${eza_tmp}/${eza_name}" -C "$eza_tmp"; then
                local eza_bin
                eza_bin=$(find "$eza_tmp" -type f -name "eza" | head -n1 || true)
                if [ -n "$eza_bin" ]; then
                    mv "$eza_bin" "$LOCAL_BIN/eza"
                    chmod +x "$LOCAL_BIN/eza"
                    print_success "Installed eza binary to $LOCAL_BIN/eza"
                fi
            else
                print_warning "Direct binary download or verification of eza failed; skipping eza."
            fi
            rm -rf "$eza_tmp"
        else
            print_warning "Direct release lookup for eza failed; skipping eza."
        fi
    else
        print_success "eza is already installed."
    fi

    # Install zoxide (smart cd directory jumper) — pin to latest release tag, never floating main
    if ! command -v zoxide >/dev/null 2>&1 && [ ! -x "$LOCAL_BIN/zoxide" ]; then
        print_info "Installing zoxide (smart directory jumping)..."
        detect_arch
        local zox_pat="^zoxide-.*-${ARCH}-unknown-linux-musl\.tar\.gz$"
        local zox_meta zox_url zox_name zox_csum zox_tag
        zox_meta=$(_fetch_release_asset_and_checksum "https://api.github.com/repos/ajeetdsouza/zoxide/releases/latest" "$zox_pat")
        IFS=$'\t' read -r zox_url zox_name zox_csum zox_tag <<< "$zox_meta"
        if [ -n "${zox_url:-}" ]; then
            local zox_tmp
            zox_tmp="$(_make_target_tmp)"
            if curl --proto '=https' --tlsv1.2 -fsSL "$zox_url" -o "${zox_tmp}/${zox_name}" \
                && _verify_tarball_sha256 "${zox_tmp}/${zox_name}" "$zox_name" "${zox_csum:-}" \
                && tar -xzf "${zox_tmp}/${zox_name}" -C "$zox_tmp"; then
                local zox_bin
                zox_bin=$(find "$zox_tmp" -type f -name "zoxide" | head -n1 || true)
                if [ -n "$zox_bin" ]; then
                    mv "$zox_bin" "$LOCAL_BIN/zoxide"
                    chmod +x "$LOCAL_BIN/zoxide"
                    print_success "Installed zoxide ${zox_tag:-latest} to $LOCAL_BIN/zoxide"
                fi
            else
                print_warning "Failed to download or verify zoxide release; skipping zoxide."
            fi
            rm -rf "$zox_tmp"
        else
            print_warning "Failed to resolve latest zoxide release archive; skipping zoxide."
        fi
    else
        print_success "zoxide is already installed."
    fi

    # Install xh (lightweight Rust HTTP/API client replacing heavy Electron clients)
    if ! command -v xh >/dev/null 2>&1 && [ ! -x "$LOCAL_BIN/xh" ]; then
        print_info "Installing xh (fast CLI HTTP/REST tester)..."
        detect_arch
        local xh_target="${ARCH}-unknown-linux-musl"
        local xh_meta xh_url xh_name xh_csum
        xh_meta=$(_fetch_release_asset_and_checksum "https://api.github.com/repos/ducaale/xh/releases/latest" "^xh-.*${xh_target}\.tar\.gz$")
        IFS=$'\t' read -r xh_url xh_name xh_csum _ <<< "$xh_meta"
        if [ -n "${xh_url:-}" ]; then
            local xh_tmp
            xh_tmp="$(_make_target_tmp)"
            if curl --proto '=https' --tlsv1.2 -fsSL "$xh_url" -o "${xh_tmp}/${xh_name}" \
                && _verify_tarball_sha256 "${xh_tmp}/${xh_name}" "$xh_name" "${xh_csum:-}" \
                && tar -xzf "${xh_tmp}/${xh_name}" -C "$xh_tmp"; then
                local xh_bin
                xh_bin=$(find "$xh_tmp" -type f -name "xh" | head -n1 || true)
                if [ -n "$xh_bin" ]; then
                    mv "$xh_bin" "$LOCAL_BIN/xh"
                    chmod +x "$LOCAL_BIN/xh"
                    print_success "Installed xh binary to $LOCAL_BIN/xh"
                fi
            fi
            rm -rf "$xh_tmp"
        else
            print_warning "Direct release download of xh failed; skipping xh."
        fi
    else
        print_success "xh is already installed."
    fi

    print_success "CLI PowerTools successfully installed!"
}

# ---------------------------------------------------------------------------
# 2. Component: Git & LazyGit TUI
# ---------------------------------------------------------------------------
install_git_tools() {
    print_section "[2/5] Installing Git Workflow & LazyGit TUI"

    print_info "Ensuring git is installed..."
    if ! command -v git >/dev/null 2>&1; then
        request_sudo_permission "Git package"
        sudo apt install -y git curl tar
    fi

    # Install LazyGit
    if ! command -v lazygit >/dev/null 2>&1 && [ ! -x "$LOCAL_BIN/lazygit" ]; then
        print_info "Installing LazyGit (terminal UI for Git in Go)..."
        detect_arch
        local lg_arch="x86_64"
        if [ "$ARCH" = "arm64" ]; then lg_arch="arm64"; fi
        if [ "$ARCH" = "armv7" ]; then lg_arch="armv6"; fi

        local lg_meta lg_url lg_name lg_csum lg_tag
        lg_meta=$(_fetch_release_asset_and_checksum "https://api.github.com/repos/jesseduffield/lazygit/releases/latest" "^lazygit_.*_Linux_${lg_arch}\.tar\.gz$")
        IFS=$'\t' read -r lg_url lg_name lg_csum lg_tag <<< "$lg_meta"
        if [ -n "${lg_url:-}" ]; then
            local lg_tmp
            lg_tmp="$(_make_target_tmp)"
            local lg_tar="${lg_tmp}/${lg_name}"
            if curl --proto '=https' --tlsv1.2 -fsSL "$lg_url" -o "$lg_tar" \
                && _verify_tarball_sha256 "$lg_tar" "$lg_name" "${lg_csum:-}" \
                && tar -xzf "$lg_tar" -C "$lg_tmp" lazygit; then
                mv "${lg_tmp}/lazygit" "$LOCAL_BIN/lazygit"
                chmod +x "$LOCAL_BIN/lazygit"
                print_success "Installed LazyGit ${lg_tag:-latest} to $LOCAL_BIN/lazygit"
            else
                print_warning "Failed to download or verify LazyGit; skipping."
            fi
            rm -rf "$lg_tmp"
        else
            print_warning "Failed to resolve latest LazyGit release; skipping."
        fi
    else
        print_success "LazyGit is already installed."
    fi

    # Install delta (syntax-highlighted git diff pager)
    if ! command -v delta >/dev/null 2>&1 && [ ! -x "$LOCAL_BIN/delta" ]; then
        local delta_cand
        delta_cand=$(apt-cache policy git-delta 2>/dev/null | awk '/Candidate:/ {print $2}' || true)
        if [ -n "$delta_cand" ] && [ "$delta_cand" != "(none)" ]; then
            request_sudo_permission "git-delta diff pager"
            sudo apt install -y git-delta
        else
            print_info "Installing delta (syntax-highlighted Git diff pager in Rust)..."
            detect_arch
            local delta_target="${ARCH}-unknown-linux-musl"
            local delta_meta delta_url delta_name delta_csum
            delta_meta=$(_fetch_release_asset_and_checksum "https://api.github.com/repos/dandavison/delta/releases/latest" "^delta-.*${delta_target}\.tar\.gz$")
            IFS=$'\t' read -r delta_url delta_name delta_csum _ <<< "$delta_meta"
            if [ -n "${delta_url:-}" ]; then
                local delta_tmp
                delta_tmp="$(_make_target_tmp)"
                if curl --proto '=https' --tlsv1.2 -fsSL "$delta_url" -o "${delta_tmp}/${delta_name}" \
                    && _verify_tarball_sha256 "${delta_tmp}/${delta_name}" "$delta_name" "${delta_csum:-}" \
                    && tar -xzf "${delta_tmp}/${delta_name}" -C "$delta_tmp"; then
                    local delta_bin
                    delta_bin=$(find "$delta_tmp" -type f -name "delta" | head -n1 || true)
                    if [ -n "$delta_bin" ]; then
                        mv "$delta_bin" "$LOCAL_BIN/delta"
                        chmod +x "$LOCAL_BIN/delta"
                        print_success "Installed delta to $LOCAL_BIN/delta"
                    fi
                fi
                rm -rf "$delta_tmp"
            else
                print_warning "Failed to download delta; skipping delta."
            fi
        fi
    else
        print_success "delta is already installed."
    fi

    # Configure helpful, safe Git defaults (scoped to TARGET_USER/TARGET_HOME)
    print_info "Configuring sensible Git defaults (safe directory, main branch, color UI)..."
    run_as_target_user git config --global init.defaultBranch main 2>/dev/null || true
    run_as_target_user git config --global color.ui auto 2>/dev/null || true
    run_as_target_user git config --global core.autocrlf input 2>/dev/null || true

    if command -v delta >/dev/null 2>&1 || [ -x "$LOCAL_BIN/delta" ]; then
        run_as_target_user git config --global core.pager delta 2>/dev/null || true
        run_as_target_user git config --global interactive.diffFilter "delta --color-only" 2>/dev/null || true
        run_as_target_user git config --global delta.navigate true 2>/dev/null || true
        run_as_target_user git config --global delta.line-numbers true 2>/dev/null || true
        print_success "Configured Git to use delta diff pager."
    fi

    # Useful git aliases
    run_as_target_user git config --global alias.st "status -s" 2>/dev/null || true
    run_as_target_user git config --global alias.lg "log --oneline --graph --decorate -n 15" 2>/dev/null || true
    run_as_target_user git config --global alias.br "branch" 2>/dev/null || true
    run_as_target_user git config --global alias.ci "commit" 2>/dev/null || true

    print_success "Git & LazyGit setup complete!"
}

# ---------------------------------------------------------------------------
# 3. Component: Dev Runtimes (uv, fnm, C/C++)
# ---------------------------------------------------------------------------
install_dev_runtimes() {
    print_section "[3/5] Installing Developer Runtimes (uv Python, fnm Node.js, C/C++ tools)"

    # C/C++ Build Essentials (System-level packages)
    print_info "Installing C/C++ build essentials (gcc, g++, make, gdb, valgrind)..."
    request_sudo_permission "C/C++ compiler toolchain"
    if [ "$EUID" -eq 0 ]; then
        apt install -y build-essential gdb valgrind cmake pkg-config
    else
        sudo apt install -y build-essential gdb valgrind cmake pkg-config
    fi

    # Python: uv (100% User-Space Astral package & virtualenv manager - ZERO root privileges)
    if ! command -v uv >/dev/null 2>&1 && [ ! -x "$LOCAL_BIN/uv" ]; then
        print_info "Installing uv in user-space ($LOCAL_BIN/uv; 0 root privileges)..."
        detect_arch
        local uv_pat="^uv-${ARCH}-unknown-linux-(gnu|musl)\.tar\.gz$"
        local uv_meta uv_url uv_name uv_csum
        uv_meta=$(_fetch_release_asset_and_checksum "https://api.github.com/repos/astral-sh/uv/releases/latest" "$uv_pat")
        IFS=$'\t' read -r uv_url uv_name uv_csum _ <<< "$uv_meta"
        if [ -n "${uv_url:-}" ]; then
            local uv_tmp
            uv_tmp="$(_make_target_tmp)"
            if curl --proto '=https' --tlsv1.2 -fsSL "$uv_url" -o "${uv_tmp}/${uv_name}" \
                && _verify_tarball_sha256 "${uv_tmp}/${uv_name}" "$uv_name" "${uv_csum:-}" \
                && tar -xzf "${uv_tmp}/${uv_name}" -C "$uv_tmp"; then
                local uv_bin uvx_bin
                uv_bin=$(find "$uv_tmp" -type f -name "uv" | head -n1 || true)
                uvx_bin=$(find "$uv_tmp" -type f -name "uvx" | head -n1 || true)
                [ -n "$uv_bin" ] && mv "$uv_bin" "$LOCAL_BIN/uv" && chmod +x "$LOCAL_BIN/uv"
                [ -n "$uvx_bin" ] && mv "$uvx_bin" "$LOCAL_BIN/uvx" && chmod +x "$LOCAL_BIN/uvx"
            else
                print_warning "Failed to download or verify uv release archive."
            fi
            rm -rf "$uv_tmp"
        else
            local uv_tmp
            uv_tmp="$(_make_target_tmp)"
            if curl --proto '=https' --tlsv1.2 -LsSf "https://astral.sh/uv/install.sh" -o "${uv_tmp}/install.sh"; then
                chmod 644 "${uv_tmp}/install.sh"
                run_as_target_user UV_INSTALL_DIR="$LOCAL_BIN" CARGO_DIST_FORCE_INSTALL_DIR="$LOCAL_BIN" UV_NO_MODIFY_PATH=1 sh "${uv_tmp}/install.sh"
                chmod +x "$LOCAL_BIN/uv" "$LOCAL_BIN/uvx" 2>/dev/null || true
            else
                print_warning "Failed to download uv installer."
            fi
            rm -rf "$uv_tmp"
        fi
    fi

    # Verify strictly user-space installation (never touches /usr/local/bin)
    if [ -x "$LOCAL_BIN/uv" ]; then
        print_success "Installed uv to $LOCAL_BIN/uv (User-space, 0 root privileges)"
    elif command -v uv >/dev/null 2>&1; then
        print_success "uv is available at $(command -v uv)"
    else
        print_warning "uv installation completed, but binary not found in $LOCAL_BIN/uv."
    fi

    # Node.js: fnm (Fast Node Manager in Rust)
    if ! command -v fnm >/dev/null 2>&1 && [ ! -x "$LOCAL_BIN/fnm" ]; then
        print_info "Installing fnm (Fast Node Manager in Rust; replaces nvm)..."
        local fnm_tmp
        fnm_tmp="$(_make_target_tmp)"
        if curl --proto '=https' --tlsv1.2 -fsSL "https://fnm.vercel.app/install" -o "${fnm_tmp}/install.sh"; then
            chmod 644 "${fnm_tmp}/install.sh"
            run_as_target_user bash "${fnm_tmp}/install.sh" --skip-shell
        else
            print_warning "Failed to download fnm installer."
        fi
        rm -rf "$fnm_tmp"
        if [ -f "$TARGET_HOME/.local/share/fnm/fnm" ] && [ ! -e "$LOCAL_BIN/fnm" ]; then
            ln -s "$TARGET_HOME/.local/share/fnm/fnm" "$LOCAL_BIN/fnm"
        fi
        chmod +x "$LOCAL_BIN/fnm" 2>/dev/null || true
        print_success "Installed fnm to $LOCAL_BIN/fnm"
    else
        print_success "fnm is already installed."
    fi

    print_success "Developer Runtimes setup complete!"
}

# ---------------------------------------------------------------------------
# 4. Component: Lightweight Containers (Docker / Podman + lazydocker)
# ---------------------------------------------------------------------------
install_containers() {
    print_section "[4/5] Installing Lightweight Containers (Docker Engine & lazydocker)"

    local c_choice="1"
    if [ "$ASSUME_YES" = false ] && [ -t 0 ]; then
        echo "Select container engine:"
        echo "  [1] Docker Engine (Standard Docker CE without Docker Desktop bloat)"
        echo "  [2] Podman (Rootless, daemonless alternative)"
        echo -en "${BOLD}Choose [1-2, Default: 1]: ${RESET}"
        read -r c_choice || c_choice="1"
        c_choice="${c_choice:-1}"
    fi

    if [ "$c_choice" = "2" ]; then
        print_info "Installing Podman..."
        request_sudo_permission "Podman container engine"
        sudo apt install -y podman
        print_success "Podman installed successfully!"
    else
        print_info "Installing Docker Engine and CLI from Debian repositories..."
        request_sudo_permission "Docker Engine & CLI (docker.io, docker-cli)"
        local docker_pkgs=(docker.io containerd)
        if apt-cache show docker-cli >/dev/null 2>&1; then
            docker_pkgs=(docker.io docker-cli containerd)
        fi
        if apt-cache show docker-compose >/dev/null 2>&1; then
            docker_pkgs+=(docker-compose)
        elif apt-cache show docker-compose-v2 >/dev/null 2>&1; then
            docker_pkgs+=(docker-compose-v2)
        fi
        sudo apt install -y "${docker_pkgs[@]}"

        # Add target user to docker group
        if ! id -nG "$TARGET_USER" 2>/dev/null | grep -qw "docker"; then
            print_info "Adding user $TARGET_USER to 'docker' group (allows docker without sudo)..."
            sudo usermod -aG docker "$TARGET_USER"
            print_warning "You will need to log out and log back in (or run 'newgrp docker') for docker group changes to take effect."
        fi

        # Service handling for both systemd and SysVinit (MX Linux & antiX support)
        if [ -d /run/systemd/system ] && command -v systemctl >/dev/null 2>&1; then
            print_info "Configuring Docker service with systemd..."
            sudo systemctl enable --now docker || true
        elif [ -x /etc/init.d/docker ]; then
            print_info "Configuring Docker service with SysVinit..."
            if command -v update-rc.d >/dev/null 2>&1; then
                sudo update-rc.d docker defaults >/dev/null 2>&1 || true
            fi
            sudo service docker start || true
        fi
        print_success "Docker Engine installed and configured!"
    fi

    # Install lazydocker (Terminal UI for Docker in Go)
    if ! command -v lazydocker >/dev/null 2>&1 && [ ! -x "$LOCAL_BIN/lazydocker" ]; then
        print_info "Installing lazydocker TUI..."
        detect_arch
        local ld_arch="x86_64"
        if [ "$ARCH" = "arm64" ]; then ld_arch="arm64"; fi
        if [ "$ARCH" = "armv7" ]; then ld_arch="armv6"; fi

        local ld_meta ld_url ld_name ld_csum
        ld_meta=$(_fetch_release_asset_and_checksum "https://api.github.com/repos/jesseduffield/lazydocker/releases/latest" "^lazydocker_.*_Linux_${ld_arch}\.tar\.gz$")
        IFS=$'\t' read -r ld_url ld_name ld_csum _ <<< "$ld_meta"
        if [ -n "${ld_url:-}" ]; then
            local ld_tmp
            ld_tmp="$(_make_target_tmp)"
            local ld_tar="${ld_tmp}/${ld_name}"
            if curl --proto '=https' --tlsv1.2 -fsSL "$ld_url" -o "$ld_tar" \
                && _verify_tarball_sha256 "$ld_tar" "$ld_name" "${ld_csum:-}" \
                && tar -xzf "$ld_tar" -C "$ld_tmp" lazydocker; then
                mv "${ld_tmp}/lazydocker" "$LOCAL_BIN/lazydocker"
                chmod +x "$LOCAL_BIN/lazydocker"
                print_success "Installed lazydocker to $LOCAL_BIN/lazydocker"
            else
                print_warning "Failed to download or verify lazydocker; skipping."
            fi
            rm -rf "$ld_tmp"
        else
            print_warning "Failed to resolve latest lazydocker release; skipping."
        fi
    else
        print_success "lazydocker is already installed."
    fi

    print_success "Container environment setup complete!"
}

# ---------------------------------------------------------------------------
# 5. Component: Local AI Developer Copilot CLI ('ai' command)
# ---------------------------------------------------------------------------
install_local_ai_copilot() {
    print_section "[5/5] Installing Local AI Copilot CLI ('ai' command)"

    local ai_bin="$LOCAL_BIN/ai"

    print_info "Creating standalone local AI assistant command at $ai_bin..."

    cat << 'EOF' > "$ai_bin"
#!/usr/bin/env bash
#
# ai — Zero-Telemetry Local AI Terminal Copilot
# Connects directly to local llama.cpp server (http://127.0.0.1:8080)
#
# Features:
#   - 100% Private, 0 Telemetry, completely offline execution
#   - Direct question answering: ai "explain tar command"
#   - Stdin piping: cat file.py | ai "find bugs in this code"
#   - Shell command generation: ai -c "find files larger than 50MB"
#

set -euo pipefail

SERVER_URL="${LLAMA_SERVER_URL:-http://127.0.0.1:8080/v1/chat/completions}"
TIMEOUT="${AI_TIMEOUT:-60}"

show_help() {
    echo "Usage: ai [OPTIONS] [PROMPT]"
    echo
    echo "Zero-telemetry local AI copilot wired to your llama.cpp server."
    echo
    echo "Options:"
    echo "  -c, --cmd         Generate a single, executable bash command and nothing else"
    echo "  -h, --help        Show this help message"
    echo
    echo "Examples:"
    echo "  ai \"Explain memory management in C++\""
    echo "  ai -c \"list all open listening ports\""
    echo "  cat main.py | ai \"review this code for performance issues\""
    echo "  git diff | ai \"write a concise commit message for these changes\""
    echo
}

# Check if llama-server is reachable
check_server() {
    if ! curl -s --max-time 2 "${SERVER_URL%/v1/chat/completions}/health" >/dev/null 2>&1 && \
       ! curl -s --max-time 2 "${SERVER_URL%/v1/chat/completions}/v1/models" >/dev/null 2>&1; then
        echo -e "\033[0;31mError: Local llama-server is not responding at ${SERVER_URL%/v1/chat/completions}\033[0m" >&2
        echo "Please start your local server first using:" >&2
        echo "  run-llama-server" >&2
        echo "or check your setup in Setup-LLAMA-CPP" >&2
        exit 1
    fi
}

COMMAND_MODE=false
PROMPT=""

while [ $# -gt 0 ]; do
    case "$1" in
        -c|--cmd)
            COMMAND_MODE=true
            shift
            ;;
        -h|--help)
            show_help
            exit 0
            ;;
        *)
            if [ -z "$PROMPT" ]; then
                PROMPT="$1"
            else
                PROMPT="$PROMPT $1"
            fi
            shift
            ;;
    esac
done

# Read from stdin if piped
STDIN_INPUT=""
if [ ! -t 0 ]; then
    STDIN_INPUT=$(cat)
fi

if [ -z "$PROMPT" ] && [ -z "$STDIN_INPUT" ]; then
    show_help
    exit 1
fi

check_server

# Build Prompt Content
FULL_PROMPT=""
if [ -n "$STDIN_INPUT" ]; then
    FULL_PROMPT="Context / File Content:
\`\`\`
$STDIN_INPUT
\`\`\`

Request: ${PROMPT:-Analyze the context provided above.}"
else
    FULL_PROMPT="$PROMPT"
fi

SYSTEM_PROMPT="You are an expert Linux developer and terminal assistant. Provide concise, clear, and direct answers."
if [ "$COMMAND_MODE" = true ]; then
    SYSTEM_PROMPT="You are a precise Linux shell command generator. Return ONLY the single executable bash command. Do not wrap in markdown quotes, backticks, or provide explanations."
fi

# Send JSON payload safely via temp file (avoids E2BIG on large piped inputs and keeps prompts out of ps/env)
PROMPT_FILE="$(mktemp)"
trap 'rm -f "$PROMPT_FILE"' EXIT
printf '%s' "$FULL_PROMPT" > "$PROMPT_FILE"

AI_SERVER_URL="$SERVER_URL" AI_TIMEOUT="$TIMEOUT" AI_SYSTEM="$SYSTEM_PROMPT" AI_PROMPT_FILE="$PROMPT_FILE" AI_CMD_MODE="$COMMAND_MODE" python3 - << 'PYEOF'
import os
import sys
import json
import urllib.request

server_url = os.environ.get("AI_SERVER_URL", "http://127.0.0.1:8080/v1/chat/completions")
try:
    timeout_sec = float(os.environ.get("AI_TIMEOUT", 60))
except ValueError:
    timeout_sec = 60.0

system_prompt = os.environ.get("AI_SYSTEM", "")
prompt_file = os.environ.get("AI_PROMPT_FILE", "")
with open(prompt_file, "r", encoding="utf-8", errors="replace") as f:
    user_prompt = f.read()
cmd_mode = os.environ.get("AI_CMD_MODE", "false") == "true"

payload = {
    "model": "local-model",
    "messages": [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ],
    "temperature": 0.2 if cmd_mode else 0.5,
    "max_tokens": 1024
}

req = urllib.request.Request(
    server_url,
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"}
)

try:
    with urllib.request.urlopen(req, timeout=timeout_sec) as response:
        res = json.loads(response.read().decode("utf-8"))
        content = res["choices"][0]["message"]["content"].strip()
        print(content)
except Exception as e:
    sys.stderr.write(f"Error querying local AI: {e}\n")
    sys.exit(1)
PYEOF
EOF

    chmod +x "$ai_bin"
    print_success "Created local AI copilot: $ai_bin"
    print_info "Usage: ai \"Explain docker in 2 lines\""
    print_info "Piping: cat code.py | ai \"Explain bugs\""
}

# ---------------------------------------------------------------------------
# Shell Environment Configuration (~/.bashrc)
# ---------------------------------------------------------------------------
configure_shell_environment() {
    print_section "Configuring Shell Environment (~/.bashrc)"

    if [ -f "$BASHRC" ]; then
        cp -p "$BASHRC" "${BASHRC}.bak.$(date +%F_%H%M%S)"
    fi

    # Remove existing block only when both start and end markers exist
    if grep -q -E "# >>> Debian-Dev-(Suite|Setup): Dev-Tools >>>" "$BASHRC" 2>/dev/null \
       && grep -q -E "# <<< Debian-Dev-(Suite|Setup): Dev-Tools <<<" "$BASHRC" 2>/dev/null; then
        sed -i -E "/# >>> Debian-Dev-(Suite|Setup): Dev-Tools >>>/,/# <<< Debian-Dev-(Suite|Setup): Dev-Tools <<</d" "$BASHRC"
    fi

    # Append fresh, clean consolidated block
    cat << 'EOF' >> "$BASHRC"

# >>> Debian-Dev-Suite: Dev-Tools >>>
# 1. Path exports
export PATH="$HOME/.local/bin:$HOME/.local/share/fnm:$HOME/llama-bin:$PATH"

# 2. Modern CLI Tool Aliases
if command -v batcat >/dev/null 2>&1 && [ ! -e "$HOME/.local/bin/bat" ]; then
    alias bat="batcat"
fi
if command -v eza >/dev/null 2>&1; then
    alias ls="eza --icons --group-directories-first"
    alias ll="eza -lh --icons --group-directories-first --git"
    alias la="eza -lah --icons --group-directories-first --git"
    alias tree="eza --tree --icons"
fi

# 3. Zoxide smart cd hook
if command -v zoxide >/dev/null 2>&1; then
    eval "$(zoxide init bash)"
    alias cd="z"
fi

# 4. FNM (Fast Node Manager) hook
if command -v fnm >/dev/null 2>&1; then
    eval "$(fnm env --use-on-cd)"
fi

# 5. Git & LazyGit Shortcuts
alias lg="lazygit"
alias lz="lazydocker"

# <<< Debian-Dev-Suite: Dev-Tools <<<
EOF

    print_success "Configured shell integration block in $BASHRC."
    print_info "Run: ${BOLD}source ~/.bashrc${RESET} to activate immediately in your current terminal."
}

# ---------------------------------------------------------------------------
# Status Inspection
# ---------------------------------------------------------------------------
do_status() {
    print_header "Developer Tools Suite — Component Status"

    echo -e "${BOLD}1. CLI PowerTools:${RESET}"
    echo "  - ripgrep (rg) : $(command -v rg 2>/dev/null || echo 'Not installed')"
    echo "  - fzf          : $(command -v fzf 2>/dev/null || echo 'Not installed')"
    echo "  - bat          : $(command -v bat 2>/dev/null || command -v batcat 2>/dev/null || ([ -x "$LOCAL_BIN/bat" ] && echo "$LOCAL_BIN/bat") || echo 'Not installed')"
    echo "  - fd           : $(command -v fd 2>/dev/null || command -v fdfind 2>/dev/null || ([ -x "$LOCAL_BIN/fd" ] && echo "$LOCAL_BIN/fd") || echo 'Not installed')"
    echo "  - eza          : $(command -v eza 2>/dev/null || ([ -x "$LOCAL_BIN/eza" ] && echo "$LOCAL_BIN/eza") || echo 'Not installed')"
    echo "  - zoxide       : $(command -v zoxide 2>/dev/null || ([ -x "$LOCAL_BIN/zoxide" ] && echo "$LOCAL_BIN/zoxide") || echo 'Not installed')"
    echo "  - xh           : $(command -v xh 2>/dev/null || ([ -x "$LOCAL_BIN/xh" ] && echo "$LOCAL_BIN/xh") || echo 'Not installed')"

    echo
    echo -e "${BOLD}2. Git & LazyGit:${RESET}"
    echo "  - git          : $(command -v git 2>/dev/null || echo 'Not installed')"
    echo "  - delta        : $(command -v delta 2>/dev/null || ([ -x "$LOCAL_BIN/delta" ] && echo "$LOCAL_BIN/delta") || echo 'Not installed')"
    echo "  - lazygit      : $(command -v lazygit 2>/dev/null || ([ -x "$LOCAL_BIN/lazygit" ] && echo "$LOCAL_BIN/lazygit") || echo 'Not installed')"

    echo
    echo -e "${BOLD}3. Developer Runtimes:${RESET}"
    local uv_path
    if command -v uv >/dev/null 2>&1; then uv_path=$(command -v uv); elif [ -x "$LOCAL_BIN/uv" ]; then uv_path="$LOCAL_BIN/uv"; else uv_path="Not installed"; fi
    echo "  - uv (Python)  : $uv_path"
    local fnm_path
    if command -v fnm >/dev/null 2>&1; then fnm_path=$(command -v fnm); elif [ -x "$LOCAL_BIN/fnm" ]; then fnm_path="$LOCAL_BIN/fnm"; else fnm_path="Not installed"; fi
    echo "  - fnm (Node.js): $fnm_path"
    echo "  - gcc / g++    : $(command -v gcc 2>/dev/null || echo 'Not installed')"
    echo "  - cmake        : $(command -v cmake 2>/dev/null || echo 'Not installed')"

    echo
    echo -e "${BOLD}4. Containers:${RESET}"
    echo "  - docker       : $(command -v docker 2>/dev/null || echo 'Not installed')"
    local compose_status="Not installed"
    if docker compose version >/dev/null 2>&1; then
        compose_status="docker compose ($(docker compose version --short 2>/dev/null || echo 'plugin'))"
    elif command -v docker-compose >/dev/null 2>&1; then
        compose_status="$(docker-compose --version 2>/dev/null | head -n1)"
    fi
    echo "  - compose      : $compose_status"
    echo "  - podman       : $(command -v podman 2>/dev/null || echo 'Not installed')"
    echo "  - lazydocker   : $(command -v lazydocker 2>/dev/null || ([ -x "$LOCAL_BIN/lazydocker" ] && echo "$LOCAL_BIN/lazydocker") || echo 'Not installed')"

    echo
    echo -e "${BOLD}5. Local AI Copilot:${RESET}"
    echo "  - ai CLI       : $([ -x "$LOCAL_BIN/ai" ] && echo "$LOCAL_BIN/ai" || echo 'Not installed')"
    echo
}

# ---------------------------------------------------------------------------
# Interactive Menu
# ---------------------------------------------------------------------------
do_interactive_install() {
    print_header "Setup Developer Tools Suite (100% FOSS & 0 Telemetry)"

    echo "Select which components to install:"
    echo
    echo -e "  ${BOLD}[1]${RESET} Modern CLI PowerTools (ripgrep, fzf, bat, fd, eza, zoxide, xh)"
    echo -e "  ${BOLD}[2]${RESET} Git Workflow & LazyGit TUI (lazygit, delta, safe configs, aliases)"
    echo -e "  ${BOLD}[3]${RESET} Dev Runtimes (uv Python, fnm Node.js, C/C++ toolchain)"
    echo -e "  ${BOLD}[4]${RESET} Lightweight Containers (Docker Engine / Podman + lazydocker)"
    echo -e "  ${BOLD}[5]${RESET} Local AI Copilot CLI ('ai' command wired to llama.cpp)"
    echo -e "  ${BOLD}[A]${RESET} ${GREEN}Install ALL 5 Components${RESET} [RECOMMENDED]"
    echo

    local choices="A"
    if [ "$ASSUME_YES" = false ] && [ -t 0 ]; then
        echo -en "${BOLD}Enter choice [e.g. 1,2,5 or A, Default: A]: ${RESET}"
        read -r choices || choices="A"
        choices="${choices:-A}"
    fi

    case "$choices" in
        [Aa]|all|ALL)
            install_cli_powertools
            install_git_tools
            install_dev_runtimes
            install_containers
            install_local_ai_copilot
            ;;
        *)
            if [[ "$choices" =~ "1" ]]; then install_cli_powertools; fi
            if [[ "$choices" =~ "2" ]]; then install_git_tools; fi
            if [[ "$choices" =~ "3" ]]; then install_dev_runtimes; fi
            if [[ "$choices" =~ "4" ]]; then install_containers; fi
            if [[ "$choices" =~ "5" ]]; then install_local_ai_copilot; fi
            ;;
    esac

    configure_shell_environment
    fix_user_ownership

    echo
    echo -e "${BOLD}${GREEN}==================================================================${RESET}"
    echo -e "${BOLD}${GREEN}  Developer Tools Setup Completed!${RESET}"
    echo -e "${BOLD}${GREEN}==================================================================${RESET}"
    echo

    echo "Please activate your environment now with:"
    echo -e "  ${CYAN}source ~/.bashrc${RESET}"
    echo
}

# ---------------------------------------------------------------------------
# Uninstallation
# ---------------------------------------------------------------------------
do_uninstall() {
    print_header "Developer Tools Suite — UNINSTALL"

    if confirm_prompt "Remove shell integration block from ~/.bashrc?" "y"; then
        if grep -q -E "# >>> Debian-Dev-(Suite|Setup): Dev-Tools >>>" "$BASHRC" 2>/dev/null; then
            cp -p "$BASHRC" "${BASHRC}.bak.$(date +%F_%H%M%S)"
            sed -i -E "/# >>> Debian-Dev-(Suite|Setup): Dev-Tools >>>/,/# <<< Debian-Dev-(Suite|Setup): Dev-Tools <<</d" "$BASHRC"
            fix_user_ownership
            print_success "Removed environment block from $BASHRC"
        fi
    fi

    if confirm_prompt "Remove custom binaries from $LOCAL_BIN (lazygit, lazydocker, ai, fd, xh, delta, eza, zoxide, fnm)?" "y"; then
        rm -f "$LOCAL_BIN/lazygit" "$LOCAL_BIN/lazydocker" "$LOCAL_BIN/ai" "$LOCAL_BIN/fd" "$LOCAL_BIN/xh" "$LOCAL_BIN/delta" "$LOCAL_BIN/eza" "$LOCAL_BIN/bat" "$LOCAL_BIN/zoxide" "$LOCAL_BIN/fnm"
        if [ "$(run_as_target_user git config --global core.pager 2>/dev/null || true)" = "delta" ]; then
            run_as_target_user git config --global --unset core.pager 2>/dev/null || true
            run_as_target_user git config --global --unset interactive.diffFilter 2>/dev/null || true
        fi
        print_success "Removed binaries from $LOCAL_BIN"
    fi

    if confirm_prompt "Uninstall APT packages (ripgrep, fzf, bat, fd-find, git-delta, docker.io, docker-cli, docker-compose)?" "n"; then
        for pkg in ripgrep fzf bat fd-find git-delta docker.io docker-cli containerd docker-compose docker-compose-v2 podman; do
            if dpkg -s "$pkg" >/dev/null 2>&1; then
                sudo apt remove -y "$pkg" || true
            fi
        done
        sudo apt autoremove -y || true
        print_success "Uninstalled APT packages."
    fi

    print_success "Uninstallation complete."
}

# ---------------------------------------------------------------------------
# Show Help
# ---------------------------------------------------------------------------
show_usage() {
    echo -e "${BOLD}Usage:${RESET} $0 [OPTION]"
    echo
    echo -e "${BOLD}Options:${RESET}"
    echo "  --install, -i              Interactive menu to choose components to install"
    echo "  --all                      Install all 5 developer components non-interactively"
    echo "  --cli                      Install Modern CLI PowerTools only"
    echo "  --git                      Install Git & LazyGit only"
    echo "  --runtimes                 Install Dev Runtimes (uv, fnm, C/C++) only"
    echo "  --docker                   Install Containers (Docker/Podman + lazydocker) only"
    echo "  --ai                       Install Local AI Copilot CLI only"
    echo "  --status, -s               Inspect which components are currently installed"
    echo "  --uninstall, -u            Interactively remove installed tools and bash configs"
    echo "  -y, --yes                  Skip confirmation prompts"
    echo "  --help, -h                 Show this help"
    echo
}

# ---------------------------------------------------------------------------
# Entrypoint CLI Parser
# ---------------------------------------------------------------------------
ACTION=""
while [ $# -gt 0 ]; do
    case "$1" in
        --install|-i) ACTION="install"; shift ;;
        --all)        ACTION="all"; shift ;;
        --cli)        ACTION="cli"; shift ;;
        --git)        ACTION="git"; shift ;;
        --runtimes)   ACTION="runtimes"; shift ;;
        --docker)     ACTION="docker"; shift ;;
        --ai)         ACTION="ai"; shift ;;
        --status|-s)  ACTION="status"; shift ;;
        --uninstall|-u) ACTION="uninstall"; shift ;;
        -y|--yes)     ASSUME_YES=true; shift ;;
        --help|-h)    show_usage; exit 0 ;;
        *)
            print_error "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

case "${ACTION}" in
    install|"")
        do_interactive_install
        ;;
    all)
        install_cli_powertools
        install_git_tools
        install_dev_runtimes
        install_containers
        install_local_ai_copilot
        configure_shell_environment
        fix_user_ownership
        ;;
    cli)
        install_cli_powertools
        configure_shell_environment
        fix_user_ownership
        ;;
    git)
        install_git_tools
        configure_shell_environment
        fix_user_ownership
        ;;
    runtimes)
        install_dev_runtimes
        configure_shell_environment
        fix_user_ownership
        ;;
    docker)
        install_containers
        configure_shell_environment
        fix_user_ownership
        ;;
    ai)
        install_local_ai_copilot
        configure_shell_environment
        fix_user_ownership
        ;;
    status)
        do_status
        ;;
    uninstall)
        do_uninstall
        ;;
esac
