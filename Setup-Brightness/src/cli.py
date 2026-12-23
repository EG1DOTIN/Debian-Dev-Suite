"""
Non-GUI command-line interface and login profile restoration for Setup-Brightness.
"""

import argparse
import json
import sys
from typing import Sequence

from .config import (
    MAX_HW_BACKLIGHT,
    MAX_SOFTWARE_BRIGHTNESS,
    MIN_HW_BACKLIGHT,
    MIN_SOFTWARE_BRIGHTNESS,
    PRESETS,
    ProfileManager,
)
from .display_manager import DisplayManager
from .hardware import HardwareBacklightManager
from .warmth import WarmthEngine


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser for brightness and night-light controls."""
    parser = argparse.ArgumentParser(
        description="Standalone, secure, lightweight GUI & CLI display brightness controller.",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument("--gui", "-g", action="store_true", help="Launch the graphical user interface")
    parser.add_argument("--list", "-l", action="store_true", help="List detected displays and hardware backlights")
    parser.add_argument("--status", action="store_true", help="Output status in JSON format")
    parser.add_argument("--set", type=int, metavar="PCT", help="Set software brightness (10-150%%)")
    parser.add_argument("--inc", type=int, metavar="PCT", help="Increase software brightness by PCT%%")
    parser.add_argument("--dec", type=int, metavar="PCT", help="Decrease software brightness by PCT%%")
    parser.add_argument("--hw-set", type=int, metavar="PCT", help="Set hardware backlight percentage (1-100%%)")
    parser.add_argument("--hw-inc", type=int, metavar="PCT", help="Increase hardware backlight by PCT%%")
    parser.add_argument("--hw-dec", type=int, metavar="PCT", help="Decrease hardware backlight by PCT%%")
    parser.add_argument("--warmth", type=int, metavar="PCT", help="Set night light warmth (0-100%%)")
    parser.add_argument(
        "--preset",
        type=str,
        metavar="NAME",
        help="Apply preset (uses saved custom defaults if set): day, office, evening, night, ultradim",
    )
    parser.add_argument(
        "--save-preset",
        type=str,
        metavar="NAME",
        help="Save custom default values for preset (day, office, evening, night, ultradim)",
    )
    parser.add_argument(
        "--reset-presets",
        action="store_true",
        help="Reset all preset defaults back to factory values",
    )
    parser.add_argument(
        "--save-profile",
        choices=("1", "2"),
        metavar="SLOT",
        help="Save current display/backlight state to custom profile slot (1 or 2)",
    )
    parser.add_argument(
        "--load-profile",
        choices=("1", "2"),
        metavar="SLOT",
        help="Load and apply saved custom profile slot (1 or 2)",
    )
    parser.add_argument("--display", type=str, metavar="NAME", help="Target specific display name (e.g. eDP-1, HDMI-1)")
    parser.add_argument("--restore", action="store_true", help="Silently restore saved settings on system startup")
    parser.add_argument(
        "--version",
        "-v",
        action="version",
        version="Brightness Controller v1.0.1 (100%% Open-Source, 0 Telemetry)",
    )
    return parser


def _restore_saved_profile(displays: Sequence[dict], hw_devices: Sequence[dict]) -> None:
    """Restore persisted hardware and software display settings quietly on login."""
    cfg = ProfileManager.load_profile()
    if not cfg:
        sys.exit(0)

    if "hw_backlight" in cfg and hw_devices:
        HardwareBacklightManager.set_backlight_percent(cfg["hw_backlight"])

    disp_cfgs = cfg.get("displays", {})
    for disp in displays:
        if disp["name"] in disp_cfgs:
            entry = disp_cfgs[disp["name"]]
            bright = entry.get("brightness", 1.0)
            gamma = entry.get("gamma", [1.0, 1.0, 1.0])
            DisplayManager.apply_display_settings(disp["name"], bright, gamma)
    sys.exit(0)


def _print_devices(displays: Sequence[dict], hw_devices: Sequence[dict]) -> None:
    """Print human-readable X11 displays and sysfs backlight controllers."""
    print("Connected X11 Displays:")
    if not displays:
        print("  (None detected or DISPLAY not available)")
    for disp in displays:
        p_str = " [Primary]" if disp["primary"] else ""
        b_pct = round(disp["brightness"] * 100)
        g = disp["gamma"]
        print(f"  • {disp['name']}{p_str}: Brightness={b_pct}% | Gamma={g[0]:.2f}:{g[1]:.2f}:{g[2]:.2f}")

    print("\nHardware Backlight Controllers:")
    if not hw_devices:
        print("  (No /sys/class/backlight device detected; use software brightness)")
    for hw in hw_devices:
        w_str = "Writable" if hw.get("writable") else "Read-Only (Run ./setup-brightness.sh --install to enable)"
        print(f"  • {hw['device']}: {hw['percent']}% ({hw['current']}/{hw['max']}) [{w_str}]")


def run_cli(args: argparse.Namespace) -> None:
    """Execute non-GUI command-line brightness, warmth, and preset actions."""
    displays = DisplayManager.get_connected_displays()
    hw_devices = HardwareBacklightManager.get_backlight_devices()

    if args.restore:
        _restore_saved_profile(displays, hw_devices)

    if args.list:
        _print_devices(displays, hw_devices)
        return

    if args.status:
        effective = ProfileManager.get_effective_presets()
        slots = {
            f"profile{s}": ProfileManager.get_saved_slot(s)
            for s in ("1", "2")
        }
        print(json.dumps({
            "displays": displays,
            "hardware_backlights": hw_devices,
            "presets": effective,
            "saved_profiles": slots,
        }, indent=2))
        return

    if args.reset_presets:
        if ProfileManager.reset_preset_overrides():
            print("[✓] Reset all presets to factory defaults.")
            return
        print("[-] Error: Failed to reset preset defaults.")
        sys.exit(1)

    if args.save_preset:
        p_name = args.save_preset.lower()
        if p_name not in PRESETS:
            print(f"[-] Error: Unknown preset '{args.save_preset}'. Choose from: {', '.join(PRESETS.keys())}")
            sys.exit(1)
        base = ProfileManager.get_effective_presets()[p_name]
        sw_pct = args.set if args.set is not None else (
            int(round(displays[0]["brightness"] * 100)) if displays else base["software_pct"]
        )
        hw_pct = args.hw_set if args.hw_set is not None else (
            hw_devices[0]["percent"] if hw_devices else base["hw_pct"]
        )
        w_pct = args.warmth if args.warmth is not None else base["warmth"]
        if ProfileManager.save_preset_override(p_name, sw_pct, hw_pct, w_pct):
            print(f"[✓] Saved custom default for preset '{p_name}': Software={sw_pct}% | HW={hw_pct}% | Warmth={w_pct}%")
            return
        print(f"[-] Error: Failed to save preset default '{p_name}'.")
        sys.exit(1)

    if args.load_profile:
        slot = ProfileManager.get_saved_slot(args.load_profile)
        if not slot:
            print(f"[-] Error: Custom Profile {args.load_profile} is empty. Save one first with --save-profile {args.load_profile} or in GUI.")
            sys.exit(1)
        if "hw_backlight" in slot and hw_devices:
            HardwareBacklightManager.set_backlight_percent(slot["hw_backlight"])
        disp_cfgs = slot.get("displays", {})
        applied = 0
        for disp in displays:
            if disp["name"] in disp_cfgs:
                entry = disp_cfgs[disp["name"]]
                bright = entry.get("brightness", 1.0)
                gamma = entry.get("gamma", [1.0, 1.0, 1.0])
                if len(gamma) == 3 and DisplayManager.apply_display_settings(disp["name"], bright, gamma):
                    applied += 1
        print(f"[✓] Loaded Custom Profile {args.load_profile} ('{slot.get('label', f'Profile {args.load_profile}')}') on {applied} display(s).")
        return

    if args.save_profile:
        slot_data = {"link_displays": True, "displays": {}}
        if hw_devices:
            slot_data["hw_backlight"] = hw_devices[0]["percent"]
        for disp in displays:
            slot_data["displays"][disp["name"]] = {
                "brightness": disp["brightness"],
                "warmth": disp.get("warmth", 0),
                "gamma": disp["gamma"],
            }
        if ProfileManager.save_slot(args.save_profile, slot_data):
            print(f"[✓] Saved current settings to Custom Profile {args.save_profile}.")
            return
        print(f"[-] Error: Failed to save Custom Profile {args.save_profile}.")
        sys.exit(1)

    if args.preset:
        p_name = args.preset.lower()
        effective = ProfileManager.get_effective_presets()
        if p_name not in effective:
            print(f"[-] Error: Unknown preset '{args.preset}'. Choose from: {', '.join(effective.keys())}")
            sys.exit(1)
        preset = effective[p_name]
        if hw_devices:
            HardwareBacklightManager.set_backlight_percent(preset["hw_pct"])
        rgb = WarmthEngine.warmth_to_rgb(preset["warmth"])
        target_displays = [d for d in displays if (not args.display or d["name"] == args.display)]
        if args.display and not target_displays:
            print(f"[-] Error: Display '{args.display}' not connected.")
            sys.exit(1)
        for disp in target_displays:
            if not DisplayManager.apply_display_settings(disp["name"], preset["software_pct"] / 100.0, rgb):
                print(f"[-] Error: Failed to apply preset to {disp['name']}.")
                sys.exit(1)
        print(f"[✓] Applied preset '{preset['name']}' ({preset['desc']})")
        return

    modified = False

    if args.hw_set is not None:
        if HardwareBacklightManager.set_backlight_percent(args.hw_set):
            clamped = max(MIN_HW_BACKLIGHT, min(MAX_HW_BACKLIGHT, args.hw_set))
            print(f"[✓] Set hardware backlight to {clamped}%")
        else:
            print("[-] Error: Failed to set hardware backlight (check permissions or --fix-permissions).")
            sys.exit(1)
        modified = True

    if args.hw_inc is not None:
        if not hw_devices:
            print("[-] Error: No hardware backlight device detected.")
            sys.exit(1)
        target_pct = min(MAX_HW_BACKLIGHT, hw_devices[0]["percent"] + args.hw_inc)
        if not HardwareBacklightManager.set_backlight_percent(target_pct):
            print("[-] Error: Failed to increase hardware backlight.")
            sys.exit(1)
        print(f"[✓] Increased hardware backlight to {target_pct}%")
        modified = True

    if args.hw_dec is not None:
        if not hw_devices:
            print("[-] Error: No hardware backlight device detected.")
            sys.exit(1)
        target_pct = max(MIN_HW_BACKLIGHT, hw_devices[0]["percent"] - args.hw_dec)
        if not HardwareBacklightManager.set_backlight_percent(target_pct):
            print("[-] Error: Failed to decrease hardware backlight.")
            sys.exit(1)
        print(f"[✓] Decreased hardware backlight to {target_pct}%")
        modified = True

    needs_x11 = any(x is not None for x in (args.set, args.inc, args.dec, args.warmth))
    target_displays = [d for d in displays if (not args.display or d["name"] == args.display)]
    if needs_x11 and not target_displays:
        print("[-] Error: No matching display connected.")
        sys.exit(1)

    if args.set is not None:
        val = max(10, min(150, args.set)) / 100.0
        for disp in target_displays:
            if not DisplayManager.apply_display_settings(disp["name"], val, disp["gamma"]):
                print(f"[-] Error: Failed to set brightness on {disp['name']}.")
                sys.exit(1)
            disp["brightness"] = val
            print(f"[✓] Set {disp['name']} software brightness to {round(val * 100)}%")
        modified = True

    if args.inc is not None:
        delta = args.inc / 100.0
        for disp in target_displays:
            new_val = max(MIN_SOFTWARE_BRIGHTNESS, min(MAX_SOFTWARE_BRIGHTNESS, disp["brightness"] + delta))
            if not DisplayManager.apply_display_settings(disp["name"], new_val, disp["gamma"]):
                print(f"[-] Error: Failed to increase brightness on {disp['name']}.")
                sys.exit(1)
            disp["brightness"] = new_val
            print(f"[✓] Increased {disp['name']} brightness: {round(new_val * 100)}%")
        modified = True

    if args.dec is not None:
        delta = args.dec / 100.0
        for disp in target_displays:
            new_val = max(MIN_SOFTWARE_BRIGHTNESS, min(MAX_SOFTWARE_BRIGHTNESS, disp["brightness"] - delta))
            if not DisplayManager.apply_display_settings(disp["name"], new_val, disp["gamma"]):
                print(f"[-] Error: Failed to decrease brightness on {disp['name']}.")
                sys.exit(1)
            disp["brightness"] = new_val
            print(f"[✓] Decreased {disp['name']} brightness: {round(new_val * 100)}%")
        modified = True

    if args.warmth is not None:
        w_val = max(0, min(100, args.warmth))
        r, g, b = WarmthEngine.warmth_to_rgb(w_val)
        for disp in target_displays:
            if not DisplayManager.apply_display_settings(disp["name"], disp["brightness"], (r, g, b)):
                print(f"[-] Error: Failed to set warmth on {disp['name']}.")
                sys.exit(1)
            disp["gamma"] = [r, g, b]
            print(f"[✓] Set {disp['name']} warmth to {w_val}% (RGB Gamma: {r}:{g}:{b})")
        modified = True

    if not modified:
        print("[!] No action specified. Use --gui, --list, --help, or --set <percent>.")
