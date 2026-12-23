"""
Automated offline unit tests for Setup-Brightness.
Covers display name sanitization, safe brightness clamping, and WarmthEngine RGB math.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

import src.config as bcfg  # noqa: E402
from src import (  # noqa: E402
    MAX_SOFTWARE_BRIGHTNESS,
    MIN_SOFTWARE_BRIGHTNESS,
    NAME_REGEX,
    ProfileManager,
    WarmthEngine,
)


class TestBrightnessController(unittest.TestCase):
    """Verify input validation, blackout prevention bounds, and color math."""

    def test_display_name_regex_sanitization(self) -> None:
        for valid_name in ("eDP-1", "HDMI-1", "DP-2", "card0-eDP-1"):
            self.assertRegex(valid_name, NAME_REGEX)

        for unsafe_name in ("eDP-1; rm -rf /", "eDP-1 && ls", "`whoami`", "HDMI 1"):
            self.assertIsNone(NAME_REGEX.match(unsafe_name))

    def test_safe_brightness_bounds_clamping(self) -> None:
        def clamp(val: float) -> float:
            return max(MIN_SOFTWARE_BRIGHTNESS, min(MAX_SOFTWARE_BRIGHTNESS, float(val)))

        self.assertEqual(clamp(0.0), 0.10)
        self.assertEqual(clamp(-0.5), 0.10)
        self.assertEqual(clamp(2.5), 1.50)
        self.assertEqual(clamp(0.75), 0.75)

    def test_warmth_to_rgb_gamma_algorithm(self) -> None:
        self.assertEqual(WarmthEngine.warmth_to_rgb(0), (1.0, 1.0, 1.0))

        r50, g50, b50 = WarmthEngine.warmth_to_rgb(50)
        self.assertEqual(r50, 1.0)
        self.assertLess(g50, 1.0)
        self.assertLess(b50, g50)

        _r100, _g100, b100 = WarmthEngine.warmth_to_rgb(100)
        self.assertLess(b100, 0.50)

    def test_customizable_presets_and_two_profile_slots(self) -> None:
        orig_dir, orig_file = bcfg.CONFIG_DIR, bcfg.CONFIG_FILE
        try:
            with tempfile.TemporaryDirectory() as td:
                bcfg.CONFIG_DIR = td
                bcfg.CONFIG_FILE = os.path.join(td, "config.json")

                # Customize preset defaults
                self.assertTrue(ProfileManager.save_preset_override("office", 72, 65, 22))
                self.assertTrue(ProfileManager.save_preset_override("evening", 48, 45, 55))
                eff = ProfileManager.get_effective_presets()
                self.assertEqual(eff["office"]["software_pct"], 72)
                self.assertEqual(eff["office"]["hw_pct"], 65)
                self.assertEqual(eff["office"]["warmth"], 22)
                self.assertEqual(eff["evening"]["software_pct"], 48)

                # Two separate saved custom profile slots
                self.assertTrue(ProfileManager.save_slot("1", {"hw_backlight": 80, "displays": {}}, label="Work"))
                self.assertTrue(ProfileManager.save_slot("2", {"hw_backlight": 25, "displays": {}}, label="Movie"))
                self.assertEqual(ProfileManager.get_saved_slot("1")["label"], "Work")
                self.assertEqual(ProfileManager.get_saved_slot("2")["label"], "Movie")
                self.assertFalse(ProfileManager.save_slot("3", {}))

                # Saving default profile preserves both custom slots & preset overrides
                self.assertTrue(ProfileManager.save_default_profile({"link_displays": True, "hw_backlight": 60, "displays": {}}))
                self.assertEqual(ProfileManager.get_saved_slot("1")["hw_backlight"], 80)
                self.assertEqual(ProfileManager.get_saved_slot("2")["hw_backlight"], 25)
                self.assertEqual(ProfileManager.get_effective_presets()["office"]["software_pct"], 72)

                # Resetting presets restores factory defaults without wiping custom slots
                self.assertTrue(ProfileManager.reset_preset_overrides())
                self.assertEqual(ProfileManager.get_effective_presets()["office"]["software_pct"], 80)
                self.assertEqual(ProfileManager.get_saved_slot("1")["hw_backlight"], 80)
        finally:
            bcfg.CONFIG_DIR, bcfg.CONFIG_FILE = orig_dir, orig_file

    def test_gui_module_imports_gamma_bounds(self) -> None:
        import src.gui as gui_mod

        self.assertEqual(gui_mod.MIN_GAMMA, 0.10)
        self.assertEqual(gui_mod.MAX_GAMMA, 2.00)

    def test_single_instance_lock_prevents_duplicates(self) -> None:
        import fcntl
        import src.gui as gui_mod

        with tempfile.TemporaryDirectory() as td:
            lock_file = Path(td) / "gui.lock"
            fd1 = gui_mod._acquire_single_instance_lock(lock_file)
            self.assertIsInstance(fd1, int)
            try:
                fd2 = gui_mod._acquire_single_instance_lock(lock_file)
                self.assertIs(fd2, False)
            finally:
                fcntl.flock(fd1, fcntl.LOCK_UN)
                os.close(fd1)

            fd3 = gui_mod._acquire_single_instance_lock(lock_file)
            self.assertIsInstance(fd3, int)
            fcntl.flock(fd3, fcntl.LOCK_UN)
            os.close(fd3)


if __name__ == "__main__":
    unittest.main()
