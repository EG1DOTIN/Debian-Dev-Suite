"""
Automated offline unit tests for Setup-GUI-Manager.
Covers catalog/autostart ID consistency, GUI prefs atomic persistence, and ANSI rendering.
"""

import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from src.ansi import ANSIColorConverter  # noqa: E402
from src.autostart import AutostartManager  # noqa: E402
from src.constants import load_gui_prefs, save_gui_prefs  # noqa: E402
from src.modules_catalog import MODULES_CONFIG  # noqa: E402


class TestGUIManagerCore(unittest.TestCase):
    """Verify catalog alignment, preference persistence, and ANSI HTML conversion."""

    def test_autostart_ids_match_modules_catalog(self) -> None:
        catalog_ids = {m["id"] for m in MODULES_CONFIG}
        autostart_ids = {item["id"] for item in AutostartManager.AUTOSTART_ITEMS}
        self.assertEqual(autostart_ids - catalog_ids, set())

    def test_gui_prefs_atomic_roundtrip_and_mode_600(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            prefs_path = Path(td) / "gui_manager.json"
            self.assertTrue(save_gui_prefs({"zoom_scale": 1.3, "console_visible": False}, prefs_path))
            mode = stat.S_IMODE(os.lstat(prefs_path).st_mode)
            self.assertEqual(mode, 0o600)
            loaded = load_gui_prefs(prefs_path)
            self.assertAlmostEqual(loaded["zoom_scale"], 1.3)
            self.assertFalse(loaded["console_visible"])

    def test_ansi_converter_escapes_html_and_styles(self) -> None:
        html_out = ANSIColorConverter.to_html("\033[0;32m<ok>\033[0m")
        self.assertIn("&lt;ok&gt;", html_out)
        self.assertNotIn("<ok>", html_out)
        self.assertIn("color:", html_out)

    def test_capture_and_drawing_modes_persist_and_clamp(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            prefs_path = Path(td) / "gui_manager.json"
            defaults = load_gui_prefs(prefs_path)
            self.assertEqual(defaults["capture_default_mode"], "screenshot")
            self.assertEqual(defaults["drawing_default_mode"], "xournalpp")
            self.assertTrue(save_gui_prefs({"capture_default_mode": "video", "drawing_default_mode": "kolourpaint"}, prefs_path))
            loaded = load_gui_prefs(prefs_path)
            self.assertEqual(loaded["capture_default_mode"], "video")
            self.assertEqual(loaded["drawing_default_mode"], "kolourpaint")
            self.assertTrue(save_gui_prefs({"capture_default_mode": "invalid", "drawing_default_mode": "invalid"}, prefs_path))
            clamped = load_gui_prefs(prefs_path)
            self.assertEqual(clamped["capture_default_mode"], "screenshot")
            self.assertEqual(clamped["drawing_default_mode"], "xournalpp")


if __name__ == "__main__":
    unittest.main()
