"""
Command-line interface for configuring, testing, inspecting, and running Setup-Battery-Monitor.
"""

import argparse
import json
from dataclasses import asdict
from typing import Optional

from .battery_reader import BatteryReader
from .config import BatteryConfig, ConfigManager, CONFIG_FILE
from .monitor import BatteryMonitorDaemon
from .sound_alert import SoundAlertEngine


def build_parser() -> argparse.ArgumentParser:
    """Create CLI parser exposing daemon, one-shot status, sound tests, and customization flags."""
    parser = argparse.ArgumentParser(
        description="Lightweight Zero-Telemetry Battery Low & Critical Sound Alert Monitor.",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument("--daemon", "-d", action="store_true", help="Run continuous battery monitor background loop")
    parser.add_argument("--init", action="store_true", help="Initialize default config and built-in offline WAV chimes")
    parser.add_argument("--check-once", action="store_true", help="Evaluate battery once and exit")
    parser.add_argument("--summary", action="store_true", help="Print one-line battery, threshold, and TLP summary")
    parser.add_argument("--status", "-s", action="store_true", help="Print live battery, TLP, and alert threshold JSON")
    parser.add_argument("--gui", "-g", action="store_true", help="Open PySide6 Threshold & Sound Customization GUI")
    parser.add_argument("--test-sound", choices=["low", "critical", "power"], help="Play test alert chime and notification")
    parser.add_argument("--low", type=int, metavar="PCT", help="Set low-battery alert threshold %% (e.g. 20 or 25)")
    parser.add_argument("--critical", type=int, metavar="PCT", help="Set critical-battery alarm threshold %% (e.g. 10)")
    parser.add_argument("--interval", type=int, metavar="SEC", help="Polling interval in seconds (default: 30)")
    parser.add_argument("--low-repeat", type=int, metavar="SEC", help="Seconds between repeated low alerts (0 = once)")
    parser.add_argument("--critical-repeat", type=int, metavar="SEC", help="Seconds between critical alarms (default: 60)")
    parser.add_argument("--rings", type=int, metavar="COUNT", help="Alarm repeat count on critical threshold (1-5)")
    parser.add_argument("--volume", type=int, metavar="PCT", help="Alert sound volume percentage (10-100)")
    parser.add_argument("--low-sound", type=str, metavar="PATH", help="Custom audio file path for low alert ('' resets)")
    parser.add_argument("--critical-sound", type=str, metavar="PATH", help="Custom audio file path for critical alert ('' resets)")
    parser.add_argument("--power-sound", type=str, metavar="PATH", help="Custom audio file path when charger plugs in ('' resets)")
    parser.add_argument("--power-chime", choices=["on", "off"], help="Enable or disable chime when AC charger connects")
    parser.add_argument("--sound", choices=["on", "off"], help="Enable or mute sound chimes")
    parser.add_argument("--notify", choices=["on", "off"], help="Enable or disable desktop notifications")
    parser.add_argument("--reset-defaults", action="store_true", help="Reset all alert settings to factory defaults")
    parser.add_argument(
        "--version",
        "-v",
        action="version",
        version="Battery Low/Critical Alert Monitor v1.1.0 (100%% Offline, 0 Telemetry)",
    )
    return parser


def apply_cli_updates(args: argparse.Namespace) -> bool:
    """Persist any threshold, timing, or custom sound options supplied via CLI."""
    changed = False
    if args.reset_defaults:
        ConfigManager.save(BatteryConfig())
        print(f"[✓] Reset settings to defaults in {CONFIG_FILE}")
        return True

    cfg = ConfigManager.load()
    if args.low is not None:
        cfg.low_threshold = args.low
        changed = True
    if args.critical is not None:
        cfg.critical_threshold = args.critical
        changed = True
    if args.interval is not None:
        cfg.poll_interval_sec = args.interval
        changed = True
    if args.low_repeat is not None:
        cfg.low_repeat_sec = args.low_repeat
        changed = True
    if args.critical_repeat is not None:
        cfg.critical_repeat_sec = args.critical_repeat
        changed = True
    if args.rings is not None:
        cfg.critical_ring_count = args.rings
        changed = True
    if args.volume is not None:
        cfg.volume_percent = args.volume
        changed = True
    if args.low_sound is not None:
        cfg.low_sound_path = args.low_sound
        changed = True
    if args.critical_sound is not None:
        cfg.critical_sound_path = args.critical_sound
        changed = True
    if args.power_sound is not None:
        cfg.power_sound_path = args.power_sound
        changed = True
    if args.power_chime is not None:
        cfg.enable_power_connected_sound = args.power_chime == "on"
        changed = True
    if args.sound is not None:
        cfg.enable_sound = args.sound == "on"
        changed = True
    if args.notify is not None:
        cfg.enable_notifications = args.notify == "on"
        changed = True

    if changed:
        clean = cfg.clamped()
        ConfigManager.save(clean)
        print(
            f"[✓] Updated settings: Low={clean.low_threshold}%, Critical={clean.critical_threshold}%, "
            f"Volume={clean.volume_percent}%, Poll={clean.poll_interval_sec}s"
        )
    return changed


def run_cli(args: argparse.Namespace, gui_launcher: Optional[object] = None) -> None:
    """Dispatch non-GUI CLI flags or launch GUI/daemon loops."""
    updated = apply_cli_updates(args)

    if args.test_sound:
        cfg = ConfigManager.load()
        if args.test_sound == "critical":
            custom, rings, urgency, icon_name = cfg.critical_sound_path, cfg.critical_ring_count, "critical", None
            title = "Test Battery Critical Alert"
            body = f"Sample critical alert trigger (Low={cfg.low_threshold}%, Critical={cfg.critical_threshold}%)."
        elif args.test_sound == "power":
            custom, rings, urgency, icon_name = cfg.power_sound_path, 1, "low", "battery-good-charging"
            title = "Test AC Power Connected Chime"
            body = "Sample chime when AC charger is plugged in (power on)."
        else:
            custom, rings, urgency, icon_name = cfg.low_sound_path, 1, "normal", None
            title = "Test Battery Low Alert"
            body = f"Sample low alert trigger (Low={cfg.low_threshold}%, Critical={cfg.critical_threshold}%)."
        sound_file = SoundAlertEngine.resolve_sound_file(args.test_sound, custom_path=custom)
        SoundAlertEngine.notify(title, body, urgency=urgency, icon_name=icon_name)
        ok = bool(sound_file and SoundAlertEngine.play_file(sound_file, volume_percent=cfg.volume_percent, rings=rings))
        print(f"[{'✓' if ok else '!'}] Played '{args.test_sound}' alert sound: {sound_file}")
        return

    if args.init:
        cfg = ConfigManager.load()
        ConfigManager.save(cfg)
        SoundAlertEngine.ensure_default_sounds()
        print(f"[✓] Initialized default config and built-in chimes in {CONFIG_FILE.parent}")
        return

    if args.status:
        snap = BatteryReader.read()
        cfg = ConfigManager.load()
        print(json.dumps({"battery": asdict(snap), "config": asdict(cfg)}, indent=2))
        return

    if args.check_once:
        daemon = BatteryMonitorDaemon()
        outcome = daemon.evaluate_once()
        print(f"[ℹ] Check outcome: {outcome}")
        return

    if args.daemon:
        BatteryMonitorDaemon().run_forever()
        return

    if args.gui and callable(gui_launcher):
        gui_launcher()
        return

    if args.summary or not updated:
        snap = BatteryReader.read()
        cfg = ConfigManager.load()
        print(
            f"Battery: {snap.capacity}% ({snap.state}) | "
            f"Alerts: Low <= {cfg.low_threshold}%, Critical <= {cfg.critical_threshold}%, "
            f"Charger Chime: {'ON' if cfg.enable_power_connected_sound else 'OFF'} | TLP: {snap.tlp_summary}"
        )
