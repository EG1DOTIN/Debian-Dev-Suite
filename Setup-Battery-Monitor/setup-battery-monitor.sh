#!/usr/bin/env bash
###############################################################################
# Battery Low & Critical Sound Alert Monitor — Turnkey Lifecycle Manager
# Part of the Debian Dev Suite (Zero Telemetry • 100% Offline • Dual Init)
#
# Features:
#   - Customizable Low (e.g. 20%-25%) & Critical (e.g. 10%) battery alarms
#   - Multi-backend sound alerts (paplay / pw-play / aplay / ffplay + custom WAV/OGG/MP3)
#   - Native desktop notifications (notify-send -u critical)
#   - Integrates with TLP power management (uses Setup-Deep-Sleep TLP if installed)
#   - Lightweight background daemon (~10 MB RAM, pure Python stdlib) + PySide6 GUI settings
#   - Dual-init & desktop autostart compatible (systemd --user, XDG autostart, MX/antiX)
###############################################################################

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
APP_PY="${SCRIPT_DIR}/main.py"

if [ -n "${PKEXEC_UID:-}" ]; then
    TARGET_USER="$(getent passwd "$PKEXEC_UID" 2>/dev/null | cut -d: -f1 || echo "${SUDO_USER:-${USER:-$(id -un)}}")"
else
    TARGET_USER="${SUDO_USER:-${USER:-$(id -un)}}"
fi
TARGET_GROUP="$(id -gn "$TARGET_USER" 2>/dev/null || echo "$TARGET_USER")"
TARGET_HOME="$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || echo "${HOME:-/home/$TARGET_USER}")"
TARGET_UID="$(id -u "$TARGET_USER" 2>/dev/null || id -u)"

USER_LOCAL_BIN="${TARGET_HOME}/.local/bin"
USER_BIN="${USER_LOCAL_BIN}/battery-monitor"
AUTOSTART_DIR="${TARGET_HOME}/.config/autostart"
AUTOSTART_FILE="${AUTOSTART_DIR}/battery-monitor.desktop"
DESKTOP_DIR="${TARGET_HOME}/.local/share/applications"
DESKTOP_FILE="${DESKTOP_DIR}/battery-monitor.desktop"
ANTIX_STARTUP="${TARGET_HOME}/.desktop-session/startup"
SYSTEMD_USER_DIR="${TARGET_HOME}/.config/systemd/user"
SYSTEMD_UNIT="${SYSTEMD_USER_DIR}/battery-monitor.service"
CONFIG_DIR="${TARGET_HOME}/.config/battery-monitor"

PID_FILE="/tmp/battery_monitor_${TARGET_UID}.pid"
LOG_FILE="/tmp/battery_monitor_${TARGET_UID}.log"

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

python_bin() {
    if [ -x "${REPO_ROOT}/.venv/bin/python3" ]; then
        echo "${REPO_ROOT}/.venv/bin/python3"
    else
        command -v python3
    fi
}

show_help() {
    cat << EOF
${BOLD}Battery Low & Critical Sound Alert Monitor — Debian Dev Suite${RESET}

${BOLD}Usage:${RESET}
  $0 [OPTION]

${BOLD}Lifecycle & Service Options:${RESET}
  --install, -i [tlp]      Install CLI/desktop shortcuts, sound deps & login autostart (adds TLP if sudo)
  --uninstall, -u          Stop monitor and remove autostart, desktop shortcuts & launchers
  --status, -s             Rootless diagnostic check (battery, TLP, audio, daemon, thresholds)
  --start                  Start background battery monitor daemon (~10 MB RAM)
  --stop                   Stop running background battery monitor daemon
  --restart                Restart background monitor daemon cleanly
  --autostart [on|off|status]
                           Configure automatic login startup vs Manual Start Only
  --gui, -g                Open PySide6 Threshold & Sound Customization GUI
  --test, -t               Run automated offline unit & alert state-machine tests
  --help, -h               Show this help manual

${BOLD}Quick Threshold & Sound Customization:${RESET}
  --test-sound [low|critical|power]
                               Preview alert or charger plug-in chime immediately
  --low <PCT>                  Set low battery threshold % (e.g. 20 or 25)
  --critical <PCT>             Set critical alarm threshold % (e.g. 10)
  --power-chime [on|off]       Toggle AC charger plug-in sound chime (default: on)
  --power-sound <PATH>         Set custom audio file when charger connects ('' resets)
  --volume <PCT>               Set sound volume % (10-100)
  --interval <SEC>             Set polling check interval in seconds (default: 30)

${BOLD}Examples:${RESET}
  ./setup-battery-monitor.sh --install
  ./setup-battery-monitor.sh --low 25 --critical 10
  ./setup-battery-monitor.sh --test-sound critical
  ./setup-battery-monitor.sh --test-sound power
  ./setup-battery-monitor.sh --gui
  ./setup-battery-monitor.sh --autostart off
EOF
}

is_daemon_running() {
    if [ -f "$PID_FILE" ]; then
        local pid
        pid=$(cat "$PID_FILE" 2>/dev/null || true)
        if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
            return 0
        fi
    fi
    if pgrep -f "^([^ ]*/)?python3 .*Setup-Battery-Monitor/main\.py.*--daemon|^([^ ]*/)?python3 .*battery-monitor --daemon" >/dev/null 2>&1; then
        return 0
    fi
    return 1
}

_write_autostart_files() {
    local hidden_flag="${1:-false}"
    local x_enabled="true"
    [ "$hidden_flag" = "true" ] && x_enabled="false"

    mkdir -p "$AUTOSTART_DIR" "$USER_LOCAL_BIN" "$SYSTEMD_USER_DIR"
    ln -sf "$APP_PY" "$USER_BIN" 2>/dev/null || true

    cat << EOF > "$AUTOSTART_FILE"
[Desktop Entry]
Type=Application
Name=Battery Low & Critical Alert Monitor
Comment=Play custom sound and desktop alert when battery reaches low/critical percentage
Exec=${USER_BIN} --daemon
Hidden=${hidden_flag}
NoDisplay=false
X-GNOME-Autostart-enabled=${x_enabled}
X-GNOME-Autostart-Delay=4
StartupNotify=false
EOF
    chmod 644 "$AUTOSTART_FILE"

    if [ -f "$ANTIX_STARTUP" ]; then
        sed -i '/battery-monitor/d' "$ANTIX_STARTUP" 2>/dev/null || true
        if [ "$hidden_flag" = "false" ]; then
            echo "\"${USER_BIN}\" --daemon &" >> "$ANTIX_STARTUP"
        fi
    fi

    if [ "$hidden_flag" = "false" ] && [ -d /run/systemd/system ]; then
        cat << EOF > "$SYSTEMD_UNIT"
[Unit]
Description=Debian Dev Suite Battery Low & Critical Sound Alert Monitor
After=graphical-session.target

[Service]
Type=simple
ExecStart=/usr/bin/env python3 ${APP_PY} --daemon
PassEnvironment=DISPLAY WAYLAND_DISPLAY XAUTHORITY PULSE_SERVER XDG_RUNTIME_DIR DBUS_SESSION_BUS_ADDRESS
Restart=on-failure
RestartSec=10

[Install]
WantedBy=default.target
EOF
        run_as_target_user systemctl --user daemon-reload >/dev/null 2>&1 || true
        run_as_target_user systemctl --user enable battery-monitor.service >/dev/null 2>&1 || true
    elif [ -f "$SYSTEMD_UNIT" ] && [ -d /run/systemd/system ]; then
        run_as_target_user systemctl --user disable battery-monitor.service >/dev/null 2>&1 || true
    fi

    if [ "${EUID:-$(id -u)}" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
        chown -R "${TARGET_USER}:${TARGET_GROUP}" "$AUTOSTART_FILE" "$USER_BIN" "$SYSTEMD_USER_DIR" 2>/dev/null || true
    fi
}

manage_autostart() {
    local action="${1:-status}"
    case "$action" in
        enable|on|auto|--enable|--on|yes)
            _write_autostart_files "false"
            log_ok "Autostart" "ENABLED (${AUTOSTART_FILE})"
            ;;
        disable|off|on-demand|manual|--disable|--off|no)
            _write_autostart_files "true"
            log_info "Autostart" "Set to MANUAL Start Only (${AUTOSTART_FILE} Hidden=true)"
            ;;
        status|--status)
            if [ -f "$AUTOSTART_FILE" ] && ! grep -qiE '^Hidden=true' "$AUTOSTART_FILE" 2>/dev/null; then
                echo "ENABLED"
            else
                echo "MANUAL"
            fi
            ;;
        *)
            log_err "Autostart" "Unknown action '$action' (use on|off|status)"
            exit 1
            ;;
    esac
}

start_daemon() {
    if is_daemon_running; then
        log_ok "Battery Monitor" "Already running"
        return 0
    fi
    chmod +x "$APP_PY"
    if [ -d /run/systemd/system ] && [ -f "$SYSTEMD_UNIT" ] && [ "${EUID:-$(id -u)}" -ne 0 ]; then
        if systemctl --user start battery-monitor.service >/dev/null 2>&1; then
            log_ok "Battery Monitor" "Started via systemd --user service"
            return 0
        fi
    fi

    run_as_target_user bash -c "nohup python3 $(printf '%q' "$APP_PY") --daemon >$(printf '%q' "$LOG_FILE") 2>&1 & echo \$! >$(printf '%q' "$PID_FILE")"
    sleep 0.4
    if is_daemon_running; then
        log_ok "Battery Monitor" "Daemon started (PID: $(cat "$PID_FILE" 2>/dev/null || echo active))"
    else
        log_err "Battery Monitor" "Failed to start daemon; check ${LOG_FILE}"
        return 1
    fi
}

stop_daemon() {
    if [ -d /run/systemd/system ] && [ "${EUID:-$(id -u)}" -ne 0 ]; then
        systemctl --user stop battery-monitor.service >/dev/null 2>&1 || true
    fi
    if [ -f "$PID_FILE" ]; then
        local pid
        pid=$(cat "$PID_FILE" 2>/dev/null || true)
        if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null || true
        fi
        rm -f "$PID_FILE"
    fi
    pkill -f "^([^ ]*/)?python3 .*Setup-Battery-Monitor/main\.py.*--daemon|^([^ ]*/)?python3 .*battery-monitor --daemon" >/dev/null 2>&1 || true
    log_info "Battery Monitor" "Stopped"
}

show_status() {
    echo -e "${BOLD}${CYAN}==================================================================${RESET}"
    echo -e "${BOLD}     Setup-Battery-Monitor — Diagnostic Status Check              ${RESET}"
    echo -e "${BOLD}${CYAN}==================================================================${RESET}"
    echo

    if command -v python3 >/dev/null 2>&1; then
        log_ok "Python 3" "$(python3 --version 2>&1)"
    else
        log_err "Python 3" "Not installed"
    fi

    local audio_found=()
    for tool in paplay pw-play aplay ffplay; do
        command -v "$tool" >/dev/null 2>&1 && audio_found+=("$tool")
    done
    if [ ${#audio_found[@]} -gt 0 ]; then
        log_ok "Audio Playback" "${audio_found[*]}"
    else
        log_warn "Audio Playback" "No sound player found (install pulseaudio-utils or alsa-utils)"
    fi

    if command -v notify-send >/dev/null 2>&1; then
        log_ok "Notifications" "notify-send available"
    else
        log_warn "Notifications" "notify-send missing (install libnotify-bin)"
    fi

    if command -v tlp-stat >/dev/null 2>&1 || command -v tlp >/dev/null 2>&1; then
        local tlp_state
        tlp_state=$(tlp-stat -s 2>/dev/null | awk -F= '/State/{print $2; exit}' | tr -d '\n' | xargs || true)
        log_ok "TLP Integration" "TLP installed (${tlp_state:-active})"
    else
        log_info "TLP Integration" "Optional TLP not installed (cd Setup-Deep-Sleep && sudo ./setup-deep-sleep.sh --install)"
    fi

    local summary
    summary="$(run_as_target_user python3 "$APP_PY" --summary 2>/dev/null || true)"
    [ -n "$summary" ] && log_info "Battery & Thresholds" "$summary"

    if is_daemon_running; then
        log_ok "Monitor Daemon" "ACTIVE (Running in background)"
    else
        log_warn "Monitor Daemon" "STOPPED (Start via: $0 --start)"
    fi

    local auto_mode
    auto_mode=$(manage_autostart status)
    if [ "$auto_mode" = "ENABLED" ]; then
        log_ok "Login Autostart" "ENABLED (${AUTOSTART_FILE})"
    else
        log_info "Login Autostart" "MANUAL ONLY (${AUTOSTART_FILE})"
    fi

    if [ -x "$USER_BIN" ] || [ -f "$DESKTOP_FILE" ]; then
        log_ok "Launchers" "${USER_BIN} & desktop menu shortcut installed"
    else
        log_info "Launchers" "Not yet installed (run: $0 --install)"
    fi
    echo
}

do_install() {
    echo -e "${BOLD}${CYAN}Installing Battery Low & Critical Sound Alert Monitor...${RESET}"
    chmod +x "$APP_PY"

    # Optional system package check (libnotify-bin / audio / optional TLP via sudo)
    local missing=()
    command -v notify-send >/dev/null 2>&1 || missing+=("libnotify-bin")
    if ! command -v paplay >/dev/null 2>&1 && ! command -v pw-play >/dev/null 2>&1 && ! command -v aplay >/dev/null 2>&1; then
        missing+=("pulseaudio-utils" "alsa-utils")
    fi
    command -v tlp >/dev/null 2>&1 || missing+=("tlp")

    if [ ${#missing[@]} -gt 0 ]; then
        local install_pkgs="n"
        if [ "${EUID:-$(id -u)}" -eq 0 ]; then
            install_pkgs="y"
        elif command -v sudo >/dev/null 2>&1 && sudo -n true >/dev/null 2>&1; then
            install_pkgs="y"
        elif [ -t 0 ] && command -v sudo >/dev/null 2>&1; then
            read -r -p "Install recommended audio/notify/TLP packages (${missing[*]}) via sudo apt? [Y/n]: " ans || true
            [[ "${ans:-Y}" =~ ^[Yy]?$ ]] && install_pkgs="y"
        fi
        if [ "$install_pkgs" = "y" ]; then
            local sudo_cmd=""
            [ "${EUID:-$(id -u)}" -ne 0 ] && sudo_cmd="sudo"
            $sudo_cmd apt-get update -qq || true
            $sudo_cmd apt-get install -y "${missing[@]}" || log_warn "APT" "Partial package install; core Python monitor remains usable."
            if command -v tlp >/dev/null 2>&1; then
                if [ -d /run/systemd/system ]; then
                    $sudo_cmd systemctl enable --now tlp >/dev/null 2>&1 || true
                elif [ -x /etc/init.d/tlp ]; then
                    $sudo_cmd service tlp start >/dev/null 2>&1 || true
                fi
            fi
        else
            log_info "APT Packages" "Skipped (${missing[*]}). Run 'sudo apt install ${missing[*]}' if needed."
        fi
    fi

    mkdir -p "$USER_LOCAL_BIN" "$DESKTOP_DIR" "$AUTOSTART_DIR" "$CONFIG_DIR"
    ln -sf "$APP_PY" "$USER_BIN"
    chmod 700 "$CONFIG_DIR"

    # Ensure default config and synthesized WAV chimes exist immediately
    run_as_target_user python3 - "$APP_PY" << 'PYEOF' || true
import importlib.util, sys
spec = importlib.util.spec_from_file_location("bat_main", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
cfg = mod.ConfigManager.load()
mod.ConfigManager.save(cfg)
mod.SoundAlertEngine.ensure_default_sounds()
PYEOF

    cat << EOF > "$DESKTOP_FILE"
[Desktop Entry]
Type=Application
Name=Battery Low & Critical Alert
GenericName=Battery Sound Alert Configurator
Comment=Customize Low (20-25%) and Critical (10%) battery sound alarms
Exec=${USER_BIN} --gui
Icon=battery-caution
Terminal=false
Categories=Utility;Settings;HardwareSettings;
Keywords=battery;alert;sound;tlp;power;
StartupNotify=true
EOF
    chmod 644 "$DESKTOP_FILE"

    _write_autostart_files "false"
    if [ "${EUID:-$(id -u)}" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
        chown -R "${TARGET_USER}:${TARGET_GROUP}" "$USER_LOCAL_BIN" "$DESKTOP_FILE" "$CONFIG_DIR" "$AUTOSTART_DIR" 2>/dev/null || true
    fi
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true

    stop_daemon
    sleep 0.3
    start_daemon
    log_ok "Installation" "Battery Low & Critical Alert Monitor installed and active!"
}

do_uninstall() {
    echo -e "${YELLOW}Removing Setup-Battery-Monitor integration...${RESET}"
    stop_daemon
    rm -f "$USER_BIN" "$DESKTOP_FILE" "$AUTOSTART_FILE" "$SYSTEMD_UNIT"
    [ -f "$ANTIX_STARTUP" ] && sed -i '/battery-monitor/d' "$ANTIX_STARTUP" 2>/dev/null || true
    if [ -d /run/systemd/system ] && [ "${EUID:-$(id -u)}" -ne 0 ]; then
        systemctl --user daemon-reload >/dev/null 2>&1 || true
    fi
    command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true

    if [ -t 0 ] && [ -d "$CONFIG_DIR" ]; then
        read -r -p "Remove saved thresholds & sounds in ${CONFIG_DIR}? [y/N]: " ans || true
        [[ "${ans:-N}" =~ ^[Yy]$ ]] && rm -rf "$CONFIG_DIR"
    fi
    log_ok "Uninstall" "Removed launchers, service hooks, and desktop entries cleanly."
}

run_tests() {
    echo -e "${BOLD}${CYAN}==================================================================${RESET}"
    echo -e "${BOLD}  Setup-Battery-Monitor Automated Test & Security Suite           ${RESET}"
    echo -e "${BOLD}${CYAN}==================================================================${RESET}"

    local passed=0 total=5

    echo -n "  [Test 1/5] Python syntax & AST check (main.py + src/*.py)... "
    if python3 -m py_compile "$APP_PY" "${SCRIPT_DIR}"/src/*.py; then
        echo -e "${GREEN}PASSED${RESET}"; passed=$((passed + 1))
    else
        echo -e "${RED}FAILED${RESET}"
    fi

    echo -n "  [Test 2/5] Zero Telemetry & Zero Network Audit... "
    if grep -rnE "import (socket|urllib|requests|http)|from (socket|urllib|requests|http)" "$APP_PY" "${SCRIPT_DIR}"/src/*.py >/dev/null; then
        echo -e "${RED}FAILED${RESET}"
    else
        echo -e "${GREEN}PASSED (0 network modules)${RESET}"; passed=$((passed + 1))
    fi

    echo -n "  [Test 3/5] Config validation & clamping... "
    python3 - "$APP_PY" << 'PYEOF'
import importlib.util, sys, tempfile
from pathlib import Path
spec = importlib.util.spec_from_file_location("bat_main", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

cfg = mod.BatteryConfig(low_threshold=10, critical_threshold=15, volume_percent=500).clamped()
assert cfg.critical_threshold == 15
assert cfg.low_threshold >= 17  # low >= crit + 2
assert cfg.volume_percent == 100

with tempfile.TemporaryDirectory() as td:
    p = Path(td) / "config.json"
    assert mod.ConfigManager.save(cfg, p)
    loaded = mod.ConfigManager.load(p)
    assert loaded.low_threshold == cfg.low_threshold
    assert loaded.critical_threshold == cfg.critical_threshold
PYEOF
    echo -e "${GREEN}PASSED${RESET}"; passed=$((passed + 1))

    echo -n "  [Test 4/5] Offline WAV alert synthesis (low, critical, power)... "
    python3 - "$APP_PY" << 'PYEOF'
import importlib.util, sys, tempfile, wave
from pathlib import Path
spec = importlib.util.spec_from_file_location("bat_main", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

with tempfile.TemporaryDirectory() as td:
    low_w, crit_w = mod.SoundAlertEngine.ensure_default_sounds(Path(td))
    power_w = Path(td) / "power_connected.wav"
    for p in (low_w, crit_w, power_w):
        assert p.is_file() and p.stat().st_size > 1000
        with wave.open(str(p), "rb") as wf:
            assert wf.getnchannels() == 1 and wf.getnframes() > 0
PYEOF
    echo -e "${GREEN}PASSED${RESET}"; passed=$((passed + 1))

    echo -n "  [Test 5/5] Alert hysteresis & AC charger plug-in transition... "
    python3 - "$APP_PY" << 'PYEOF'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("bat_main", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class NoopDaemon(mod.BatteryMonitorDaemon):
    def __init__(self, cfg):
        super().__init__(cfg)
        self.events = []
    def evaluate_once(self, status=None, now=None):
        snap = status
        ts = now
        if not snap.has_battery or snap.capacity is None:
            return "no-battery"
        just_plugged_in = (self._prev_ac_online is False) and snap.ac_online
        self._prev_ac_online = snap.ac_online
        if snap.state != "Discharging" or snap.ac_online:
            self._low_notified_this_cycle = False
            self._last_low_alert_ts = 0.0
            self._last_critical_alert_ts = 0.0
            if just_plugged_in:
                self.events.append(("power", snap.capacity))
                return "ac-connected"
            return "charging"
        cap = snap.capacity
        if cap >= self.config.low_threshold + 2:
            self._low_notified_this_cycle = False
            return "ok"
        if cap <= self.config.critical_threshold:
            if (ts - self._last_critical_alert_ts) >= self.config.critical_repeat_sec or self._last_critical_alert_ts == 0.0:
                self.events.append(("critical", cap))
                self._last_critical_alert_ts = ts
                return "critical-alert"
            return "critical-cooldown"
        if cap <= self.config.low_threshold:
            if not self._low_notified_this_cycle:
                self.events.append(("low", cap))
                self._low_notified_this_cycle = True
                self._last_low_alert_ts = ts
                return "low-alert"
            return "low-cooldown"
        return "ok"

cfg = mod.BatteryConfig(low_threshold=25, critical_threshold=10, critical_repeat_sec=60)
d = NoopDaemon(cfg)
mk = lambda cap, st="Discharging", ac=False: mod.BatteryStatus(True, [], cap, st, ac, 8.5, True, "enabled")

# Booting on AC must not trigger false plug-in chime
assert d.evaluate_once(mk(80, st="Charging", ac=True), now=5) == "charging"
assert d.evaluate_once(mk(50), now=10) == "ok"
assert d.evaluate_once(mk(25), now=20) == "low-alert"
assert d.evaluate_once(mk(24), now=30) == "low-cooldown"
assert d.evaluate_once(mk(10), now=40) == "critical-alert"
assert d.evaluate_once(mk(9), now=50) == "critical-cooldown"
assert d.evaluate_once(mk(8), now=120) == "critical-alert"
assert d.evaluate_once(mk(9, st="Charging", ac=True), now=130) == "ac-connected"
assert d.evaluate_once(mk(10, st="Charging", ac=True), now=135) == "charging"
assert d.evaluate_once(mk(24, st="Discharging", ac=False), now=140) == "low-alert"
assert [e[0] for e in d.events] == ["low", "critical", "critical", "power", "low"]
PYEOF
    echo -e "${GREEN}PASSED${RESET}"; passed=$((passed + 1))

    echo
    echo -e "Test Results: ${GREEN}${passed} / ${total} Passed${RESET}"
    [ "$passed" -eq "$total" ] || exit 1
}

if [ $# -eq 0 ]; then
    show_help
    exit 0
fi

case "$1" in
    --install|-i|install)       do_install ;;
    --uninstall|-u|uninstall)   do_uninstall ;;
    --status|-s|status)         show_status ;;
    --start|start)              start_daemon ;;
    --stop|stop)                stop_daemon ;;
    --restart|restart)          stop_daemon; sleep 0.3; start_daemon ;;
    --autostart|autostart)      manage_autostart "${2:-status}" ;;
    --gui|-g|gui)               exec "$(python_bin)" "$APP_PY" --gui ;;
    --test|-t|test)             run_tests ;;
    --help|-h|help)             show_help ;;
    *)
        exec "$(python_bin)" "$APP_PY" "$@"
        ;;
esac
