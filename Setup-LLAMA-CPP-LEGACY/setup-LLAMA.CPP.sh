#!/usr/bin/env bash
#
# setup-LLAMA.CPP.sh
#
# Install or uninstall llama.cpp on legacy / low-spec systems
# (Older 64-bit dual-core CPUs without AVX/SSE4.2, sub-4GB RAM, lightweight Linux).
#
# Usage:
#   ./setup-LLAMA.CPP.sh --install
#   ./setup-LLAMA.CPP.sh --uninstall
#

set -euo pipefail

# ---------------------------------------------------------------------------
# Dynamic User & Paths (Zero Hardcoding)
# ---------------------------------------------------------------------------
TARGET_USER="${SUDO_USER:-}"
if [ -z "$TARGET_USER" ] && [ -n "${PKEXEC_UID:-}" ]; then
    TARGET_USER="$(getent passwd "$PKEXEC_UID" 2>/dev/null | cut -d: -f1 || true)"
fi
TARGET_USER="${TARGET_USER:-${USER:-$(id -un)}}"
TARGET_HOME="$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || echo "${HOME:-/home/$TARGET_USER}")"

LLAMA_DIR="$TARGET_HOME/llama.cpp"
MODELS_DIR="$TARGET_HOME/models"
SWAPFILE="/swapfile"
MODEL_FILE="$MODELS_DIR/qwen2.5-0.5b-instruct-q4_k_m.gguf"
MODEL_URL="https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/Qwen2.5-0.5B-Instruct-Q4_K_M.gguf"

DEPENDENCIES=(git cmake build-essential curl ca-certificates)
REMOVE_SAFE_DEPS=(cmake build-essential)
AUTO_YES=0

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
print_separator() {
    echo
    echo "== $1 =="
}

confirm_prompt() {
    # Usage: confirm_prompt "Question?" [default: y/n]
    local question="$1"
    local default="${2:-n}"
    local reply

    if [ "$AUTO_YES" -eq 1 ]; then
        # Never let --yes silently override destructive default-"n" prompts (models, /swapfile, build-essential)
        [ "$default" = "y" ] && return 0 || return 1
    fi
    if [ ! -t 0 ]; then
        [ "$default" = "y" ] && return 0 || return 1
    fi

    if [ "$default" = "y" ]; then
        read -r -p "$question [Y/n]: " reply || reply="y"
        reply="${reply:-y}"
    else
        read -r -p "$question [y/N]: " reply || reply="n"
        reply="${reply:-n}"
    fi

    case "$reply" in
        [Yy]|[Yy][Ee][Ss]) return 0 ;;
        *) return 1 ;;
    esac
}

# ---------------------------------------------------------------------------
# Usage / Help
# ---------------------------------------------------------------------------
show_usage() {
    echo "Usage: $0 [OPTION]"
    echo
    echo "Options:"
    echo "  --install      Install llama.cpp, dependencies, swap, and download a model"
    echo "  --status       Display build status, CPU flags, swap space, and local models"
    echo "  --uninstall    Remove llama.cpp, models, and optionally dependencies/swap"
    echo "  --yes, -y      Skip interactive confirmation prompts"
    echo "  --help, -h     Show this help message"
    echo
    echo "Examples:"
    echo "  $0 --install"
    echo "  $0 --status"
    echo "  $0 --uninstall"
}

do_status() {
    print_separator "llama.cpp Legacy Status"
    local arch ram_mb swap_mb model_count
    arch="$(uname -m 2>/dev/null || echo unknown)"
    ram_mb="$(free -m | awk '/^Mem:/ {print $2}' || echo 0)"
    swap_mb="$(free -m | awk '/^Swap:/ {print $2}' || echo 0)"
    echo "Architecture : $arch"
    echo "Memory       : ${ram_mb} MB RAM | ${swap_mb} MB Swap"
    if [ -x "$LLAMA_DIR/build/bin/llama-cli" ]; then
        echo "Binary       : INSTALLED ($LLAMA_DIR/build/bin/llama-cli)"
    else
        echo "Binary       : NOT INSTALLED"
    fi
    if [ -d "$MODELS_DIR" ]; then
        model_count="$(find "$MODELS_DIR" -maxdepth 2 -type f -name '*.gguf' 2>/dev/null | wc -l)"
        echo "Models       : $model_count .gguf file(s) in $MODELS_DIR"
    else
        echo "Models       : $MODELS_DIR not found"
    fi
}

# ---------------------------------------------------------------------------
# Install
# ---------------------------------------------------------------------------
do_install() {
    echo
    echo "========================================"
    echo "  llama.cpp — INSTALL (Legacy Hardware)"
    echo "  Target: Older CPUs without AVX/SSE4.2 & Low-RAM Systems"
    echo "========================================"

    # --- OS Detection ---
    print_separator "Checking operating system"
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        echo "Detected: ${PRETTY_NAME:-unknown}"
    else
        echo "Cannot identify the operating system."
        exit 1
    fi

    # Enforce single active llama.cpp variant (modern vs legacy) based on hardware
    local variant_file="${TARGET_HOME}/.local/share/dev-setups/llama-cpp-variant"
    local installed_variant=""
    if [ -f "$variant_file" ]; then
        installed_variant="$(head -n1 "$variant_file" | tr -d '[:space:]')"
    elif [ -x "$LLAMA_DIR/build/bin/llama-cli" ]; then
        if [ -f "$LLAMA_DIR/build/compile_commands.json" ] && grep -q -- "-DGGML_AVX=OFF\|-mno-avx" "$LLAMA_DIR/build/compile_commands.json" 2>/dev/null; then
            installed_variant="legacy"
        else
            installed_variant="modern"
        fi
    fi
    if [ "$installed_variant" = "modern" ] && [ -d "$LLAMA_DIR" ]; then
        echo "ERROR: Setup-LLAMA-CPP (Modern) is currently installed at $LLAMA_DIR." >&2
        echo "Only one llama.cpp variant can be active at a time." >&2
        echo "Uninstall the modern variant first: cd ../Setup-LLAMA-CPP && ./setup-LLAMA.CPP.sh --uninstall" >&2
        exit 1
    fi

    local hw_arch ram_mb
    hw_arch="$(uname -m 2>/dev/null || echo unknown)"
    ram_mb="$(LC_ALL=C free -m 2>/dev/null | awk '/^Mem:/ {print $2}' || echo 0)"
    if { [ "$hw_arch" = "x86_64" ] || [ "$hw_arch" = "aarch64" ]; } \
       && [ "${ram_mb:-0}" -ge 3500 ] \
       && { [ "$hw_arch" != "x86_64" ] || grep -qm1 -E '\bavx\b' /proc/cpuinfo 2>/dev/null; }; then
        echo "WARNING: Hardware check recommends Setup-LLAMA-CPP (Modern) for this machine (${hw_arch}, ${ram_mb} MB RAM, AVX available)."
        if ! confirm_prompt "Continue installing the Legacy variant anyway?" "n"; then
            echo "Use: cd ../Setup-LLAMA-CPP && ./setup-LLAMA.CPP.sh --install"
            exit 0
        fi
    fi

    # --- Dependencies ---
    print_separator "Updating package lists"
    sudo apt update

    print_separator "Installing dependencies"
    sudo apt install -y "${DEPENDENCIES[@]}"

    # --- Swap ---
    print_separator "Checking swap space"
    SWAP_SIZE=$(free -m | awk '/^Swap:/ {print $2}')
    if [ "$SWAP_SIZE" -eq 0 ]; then
        echo "Notice: No active swap detected on this system."
        if [ -f "$SWAPFILE" ]; then
            echo "Notice: $SWAPFILE already exists on disk (inactive). Skipping creation to avoid overwriting."
        elif confirm_prompt "Older systems (<4GB RAM) need swap for compiling. Create a 2GB swapfile (requires sudo)?" "y"; then
            echo "Creating a 2 GB swap file..."
            sudo dd if=/dev/zero of="$SWAPFILE" bs=1M count=2048 status=progress
            sudo chmod 600 "$SWAPFILE"
            sudo mkswap "$SWAPFILE"
            sudo swapon "$SWAPFILE"
            if ! grep -qE "^[[:space:]]*${SWAPFILE}[[:space:]]" /etc/fstab; then
                sudo cp -p /etc/fstab "/etc/fstab.bak.$(date +%F_%H%M%S)"
                echo "$SWAPFILE none swap sw 0 0" | sudo tee -a /etc/fstab
            fi
            echo "Swap created and enabled successfully."
        else
            echo "Skipped swap creation. Proceeding without swap."
        fi
    else
        echo "Swap space already active (${SWAP_SIZE} MB)."
    fi

    # --- Clone / Update ---
    print_separator "Downloading llama.cpp"
    cd "$TARGET_HOME"

    if [ -d "$LLAMA_DIR" ]; then
        echo "llama.cpp already exists; updating it..."
        cd "$LLAMA_DIR"
        git pull --ff-only || true
    else
        git clone https://github.com/ggml-org/llama.cpp.git "$LLAMA_DIR"
        cd "$LLAMA_DIR"
    fi

    # --- Configure ---
    print_separator "Configuring llama.cpp for CPU-only use (legacy CPU safe flags)"
    local host_arch
    host_arch="$(uname -m 2>/dev/null || echo x86_64)"
    local -a arch_cmake_flags=()
    if [ "$host_arch" = "x86_64" ]; then
        arch_cmake_flags=(
            "-DCMAKE_C_FLAGS=-march=x86-64 -mtune=generic -mno-sse4.1 -mno-sse4.2 -mno-popcnt"
            "-DCMAKE_CXX_FLAGS=-march=x86-64 -mtune=generic -mno-sse4.1 -mno-sse4.2 -mno-popcnt"
        )
    fi
    cmake -B build \
        -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
        "${arch_cmake_flags[@]}" \
        -DGGML_NATIVE=OFF \
        -DGGML_SSE42=OFF \
        -DGGML_AVX=OFF \
        -DGGML_AVX2=OFF \
        -DGGML_AVX512=OFF \
        -DGGML_FMA=OFF \
        -DGGML_F16C=OFF \
        -DGGML_BMI2=OFF \
        -DGGML_LLAMAFILE=OFF

    # --- Build ---
    print_separator "Compiling llama.cpp (single-threaded to save RAM)"
    echo "This may take a while on a low-memory computer."
    cmake --build build --config Release --clean-first -j1

    # --- Verify ---
    print_separator "Verifying build flags"
    if [ -f "$LLAMA_DIR/build/compile_commands.json" ]; then
        if grep -q -- '-msse4.2' "$LLAMA_DIR/build/compile_commands.json" 2>/dev/null; then
            echo "WARNING: SSE4.2 was enabled in the build. This will crash on older CPUs lacking SSE4.2."
            echo "Check your cmake flags and rebuild."
        elif grep -q -- '-march=native' "$LLAMA_DIR/build/compile_commands.json" 2>/dev/null; then
            echo "WARNING: -march=native was used. This may enable unsupported instructions."
        else
            echo "Build flags look correct (no SSE4.2 or -march=native detected)."
        fi
    else
        echo "compile_commands.json not found; skipping flag verification."
    fi

    # --- Models ---
    print_separator "Creating model directory"
    mkdir -p "$MODELS_DIR"

    print_separator "Downloading a small model"
    if [ -f "$MODEL_FILE" ]; then
        echo "Model already exists: $MODEL_FILE"
    else
        echo "Downloading Qwen2.5-0.5B-Instruct Q4_K_M..."
        echo "This may take several minutes on a slow connection."
        if curl -fSL -o "${MODEL_FILE}.part" "$MODEL_URL" && [ -s "${MODEL_FILE}.part" ]; then
            mv "${MODEL_FILE}.part" "$MODEL_FILE"
            echo "Model downloaded successfully."
        else
            rm -f "${MODEL_FILE}.part"
            echo "WARNING: Model download failed. You can download it manually later."
            echo "URL: $MODEL_URL"
            echo "Save to: $MODEL_FILE"
        fi
    fi

    # --- Done ---
    print_separator "Testing installation"
    if [ -x "$LLAMA_DIR/build/bin/llama-cli" ]; then
        mkdir -p "$(dirname "$variant_file")"
        printf 'legacy\n' > "$variant_file"
        echo
        echo "==========================================="
        echo "  Installation completed successfully!"
        echo "==========================================="
        echo
        echo "To test, run:"
        echo "  $LLAMA_DIR/build/bin/llama-cli --help"
        echo
        echo "To run the model:"
        echo "  $LLAMA_DIR/build/bin/llama-cli \\"
        echo "    -m $MODEL_FILE \\"
        echo "    -c 512 -b 16 -t 2 -n 128 \\"
        echo "    -p \"Explain Linux in simple words.\""
    else
        echo "Compilation finished, but llama-cli was not found."
        exit 1
    fi
}

# ---------------------------------------------------------------------------
# Uninstall
# ---------------------------------------------------------------------------
do_uninstall() {
    echo
    echo "========================================"
    echo "  llama.cpp — UNINSTALL"
    echo "========================================"
    echo

    local removed_something=false

    # --- llama.cpp directory ---
    if [ -d "$LLAMA_DIR" ]; then
        echo "Found llama.cpp at: $LLAMA_DIR"
        if confirm_prompt "Remove the llama.cpp directory ($LLAMA_DIR)?" "y"; then
            rm -rf "$LLAMA_DIR"
            rm -f "${TARGET_HOME}/.local/share/dev-setups/llama-cpp-variant"
            echo "Removed: $LLAMA_DIR"
            removed_something=true
        else
            echo "Skipped."
        fi
    else
        echo "llama.cpp directory not found at $LLAMA_DIR (already removed or never installed)."
    fi
    echo

    # --- Model files ---
    if [ -d "$MODELS_DIR" ]; then
        local model_count
        model_count=$(find "$MODELS_DIR" -type f -name "*.gguf" 2>/dev/null | wc -l)
        echo "Found models directory at: $MODELS_DIR ($model_count .gguf file(s))"

        if [ "$model_count" -gt 0 ]; then
            echo "Model files found:"
            find "$MODELS_DIR" -type f -name "*.gguf" -exec ls -lh {} \;
            echo
        fi

        if confirm_prompt "Remove the models directory and all model files ($MODELS_DIR)?" "n"; then
            rm -rf "$MODELS_DIR"
            echo "Removed: $MODELS_DIR"
            removed_something=true
        else
            echo "Skipped. Your models are still at $MODELS_DIR"
        fi
    else
        echo "Models directory not found at $MODELS_DIR."
    fi
    echo

    # --- Swap file ---
    if [ -f "$SWAPFILE" ]; then
        echo "Found swap file: $SWAPFILE"
        SWAP_ACTIVE=$(swapon --show=NAME --noheadings 2>/dev/null | grep -cxF "$SWAPFILE" || true)

        if confirm_prompt "Remove the swap file ($SWAPFILE)?" "n"; then
            if [ "$SWAP_ACTIVE" -gt 0 ]; then
                echo "Disabling swap..."
                sudo swapoff "$SWAPFILE"
            fi
            sudo rm -f "$SWAPFILE"
            # Remove anchored fstab entry safely with backup
            if grep -qE "^[[:space:]]*${SWAPFILE}[[:space:]]" /etc/fstab 2>/dev/null; then
                echo "Removing swap entry from /etc/fstab..."
                sudo cp -p /etc/fstab "/etc/fstab.bak.$(date +%F_%H%M%S)"
                sudo sed -i -E "\|^[[:space:]]*${SWAPFILE}[[:space:]]|d" /etc/fstab
            fi
            echo "Removed: $SWAPFILE"
            removed_something=true
        else
            echo "Skipped. Swap file kept."
        fi
    else
        echo "No swap file found at $SWAPFILE."
    fi
    echo

    # --- Dependencies ---
    echo "Optional build dependencies installed for llama.cpp:"
    echo "  ${REMOVE_SAFE_DEPS[*]}"
    echo
    echo "NOTE: Core TLS/network utilities (curl, ca-certificates, git) are kept untouched."
    echo

    if confirm_prompt "Remove build dependency packages (${REMOVE_SAFE_DEPS[*]})?" "n"; then
        echo "Removing packages..."
        sudo apt remove -y "${REMOVE_SAFE_DEPS[@]}"
        echo
        if confirm_prompt "Also run 'apt autoremove' to clean up unused packages?" "y"; then
            sudo apt autoremove -y
        fi
        echo "Dependencies removed."
        removed_something=true
    else
        echo "Skipped. Dependencies kept."
    fi

    # --- Summary ---
    echo
    echo "========================================"
    if [ "$removed_something" = true ]; then
        echo "  Uninstall complete."
    else
        echo "  Nothing was removed."
    fi
    echo "========================================"
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
ACTION=""
while [ $# -gt 0 ]; do
    case "$1" in
        --yes|-y)
            AUTO_YES=1
            shift
            ;;
        --install|-i)
            ACTION="install"; shift ;;
        --status|-s)
            ACTION="status"; shift ;;
        --uninstall|-u)
            ACTION="uninstall"; shift ;;
        --help|-h)
            show_usage; exit 0 ;;
        *)
            echo "Error: Unknown option '$1'"
            echo
            show_usage
            exit 1
            ;;
    esac
done

case "$ACTION" in
    install)
        do_install
        ;;
    status)
        do_status
        ;;
    uninstall)
        do_uninstall
        ;;
    "")
        echo "Error: No option specified."
        echo
        show_usage
        exit 1
        ;;
esac
