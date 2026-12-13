# Setup-Battery-Monitor: Customizable Low & Critical Battery Sound Alerts

> **100% Free & Open-Source • Zero Telemetry • Ultra-Lightweight (~10 MB Daemon RAM) • TLP Aware**  
> Plays customizable acoustic alarms and urgent desktop notifications (`notify-send`) whenever battery drops below user-configured **Low** (e.g. `20%–25%`) or **Critical** (e.g. `10%`) percentages—automatically silencing once AC power is connected.

---

## 1. Key Features & Architecture

- **Custom Thresholds (`--low` / `--critical`)**: Independently configure when the gentle **Low Warning** chime fires (default `20%`, easily set to `25%` or any range `5%–60%`) and when the urgent **Critical Alarm** triggers (default `10%`, configurable `2%–40%`).
- **Offline Synthesized + Custom Audio**: Includes built-in locally generated WAV tones (`low_alert.wav`, `critical_alert.wav`, and upbeat `power_connected.wav`) requiring zero extra downloads, or browse any custom `.wav`, `.oga`, `.ogg`, or `.mp3` file.
- **AC Charger Plug-In Sound (`<= 1s`)**: Immediately chimes with an ascending chime + optional notification when AC power connects (`AC On-Line`), pairing acoustic feedback with Conky's AC indicator (`--power-chime on|off`, `--power-sound`).
- **Universal Linux Audio Backends**: Automatically plays via `paplay` (PulseAudio / PipeWire-Pulse), `pw-play` (PipeWire native), `aplay` (ALSA for minimal antiX / MX Linux), `canberra-gtk-play`, or `ffplay`.
- **Smart Hysteresis & Cooldowns**: Fires only while `Discharging` (never while `Charging` or `Full`), resets automatically when plugged in, and repeats critical alarms every `60s` until power is restored.
- **TLP Power Integration**: Detects and summarizes `tlp` / `tlp-stat` alongside kernel `/sys/class/power_supply/BAT*` capacity and discharge wattage, and optionally installs `tlp` during `--install`. Pair with **[Setup-Deep-Sleep](../Setup-Deep-Sleep/README.md)** for full S3 kernel deep-sleep + TLP battery tuning.
- **Zero-Telemetry Dual-Init Compatibility**: Uses XDG autostart (`~/.config/autostart/battery-monitor.desktop`), MX/antiX session hooks, and optional `systemd --user` service.

---

## 2. Folder Structure

```text
Setup-Battery-Monitor/
├── main.py                      # Unified entrypoint (--daemon, --status, --gui, --test-sound, CLI flags)
├── setup-battery-monitor.sh     # Lifecycle installer, daemon manager, --autostart & automated --test suite
├── pyrightconfig.json           # Module-scoped Pyright/Pyrefly workspace configuration
├── README.md                    # Complete setup, architecture, class/function reference & examples
└── src/                         # Modular Python package
    ├── __init__.py              # Package re-exports
    ├── config.py                # BatteryConfig dataclass, ConfigManager (~/.config/battery-monitor/config.json)
    ├── battery_reader.py        # BatteryReader (/sys/class/power_supply/BAT*) & optional TLP status probe
    ├── sound_alert.py           # SoundAlertEngine (WAV tone synthesizer, multi-backend player & notify-send)
    ├── monitor.py               # BatteryMonitorDaemon (Low/Critical hysteresis & cooldown state machine)
    ├── cli.py                   # build_parser(), apply_cli_updates(), run_cli()
    └── gui.py                   # Optional PySide6 visual threshold, volume & custom sound configurator (--gui)
└── tests/
    └── test_battery_monitor.py  # Automated unittest suite (config, WAV, notifications, hysteresis, CLI)
```

---

## 3. Quick Installation & Commands

### Install & Start Background Monitor
```bash
cd Setup-Battery-Monitor
chmod +x setup-battery-monitor.sh main.py
./setup-battery-monitor.sh --install
```

### Customize Thresholds, Volume & Sounds (CLI or GUI)
```bash
# Customize Low to 25%, Critical to 10%, and volume to 90%
./setup-battery-monitor.sh --low 25 --critical 10 --volume 90

# Repeat critical alarm every 45 seconds (3 chimes each time), repeat low warning every 5 minutes
./setup-battery-monitor.sh --critical-repeat 45 --rings 3 --low-repeat 300

# Use custom sound files (pass "" to reset back to built-in offline WAV chimes)
./setup-battery-monitor.sh --critical-sound /usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga

# Open visual PySide6 Settings & Test GUI
./setup-battery-monitor.sh --gui
```

### Service, Autostart & Diagnostic Controls
```bash
./setup-battery-monitor.sh --status            # Rootless health, battery & TLP check
./setup-battery-monitor.sh --test-sound low      # Test low battery sound & notification
./setup-battery-monitor.sh --test-sound critical # Test urgent critical alarm
./setup-battery-monitor.sh --test-sound power    # Test AC charger plug-in sound chime
./setup-battery-monitor.sh --power-chime off     # Mute charger plug-in chime if desired
./setup-battery-monitor.sh --start             # Start background daemon
./setup-battery-monitor.sh --stop              # Stop background daemon
./setup-battery-monitor.sh --autostart off     # Switch to Manual Start Only
./setup-battery-monitor.sh --autostart on      # Re-enable automatic login startup
./setup-battery-monitor.sh --test              # Run automated syntax, telemetry & unittest suite
./setup-battery-monitor.sh --uninstall         # Stop daemon & remove shortcuts cleanly
```

---

## 4. Python Modules, Classes & Functions Reference

| Source File | Symbols | Description |
|---|---|---|
| `main.py` | `main()`, `_lazy_gui()` | Entrypoint dispatching background daemon, CLI commands, or lazy-loading PySide6 `--gui`. |
| `src/config.py` | `BatteryConfig`, `ConfigManager`, `ensure_xdg_runtime_dir()` | Defines thresholds (`low_threshold=20`, `critical_threshold=10`), bounds clamping (`clamped()`), and atomic `0600` JSON storage. |
| `src/battery_reader.py` | `BatteryStatus`, `BatteryReader.read()`, `read_ac_online_fast()`, `query_tlp_summary()` | Scans `/sys/class/power_supply/` (`BAT*` + `Mains` AC), fast 1s AC edge probe, and `tlp-stat -s` telemetry. |
| `src/sound_alert.py` | `SoundAlertEngine`, `_write_tone_wav()`, `ensure_power_sound()` | Synthesizes offline 16-bit PCM `.wav` chimes (low, critical, power-connected) and plays via `paplay`/`pw-play`/`aplay`/`canberra-gtk-play`/`ffplay`, plus `notify-send`. |
| `src/monitor.py` | `BatteryMonitorDaemon.evaluate_once()`, `_trigger_power_connected()`, `run_forever()` | Stateful hysteresis loop distinguishing `ac-connected`, `charging`, `low-alert`, `low-cooldown`, `critical-alert`, and `critical-cooldown`. |
| `src/cli.py` | `build_parser()`, `apply_cli_updates()`, `run_cli()` | Parses and applies threshold, timing, audio, test, status JSON, and daemon flags. |
| `src/gui.py` | `launch_gui()`, `BatteryAlertWindow` | PySide6 window showing live battery/TLP telemetry, threshold spinboxes, audio picker dialogs, and preview buttons. |

---

## 5. Privacy & Safety Verification

- **Absolute 0 Network Calls**: Contains zero HTTP/socket imports; all sound synthesis, alerts, and sysfs reads remain local.
- **Zero-Root Daemon**: Runs strictly in user space (`chmod 600 ~/.config/battery-monitor/config.json`) without elevating background daemons.
- **Clamped Safety Bounds**: `BatteryConfig.clamped()` enforces `critical_threshold` (`2–40%`) and `low_threshold >= critical_threshold + 2` so thresholds never invert.
