"""
Automated offline unit tests for Setup-Brightness.
Covers display name sanitization, safe brightness clamping, and WarmthEngine RGB math.
"""

import sys
import unittest
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from src import (  # noqa: E402
    MAX_SOFTWARE_BRIGHTNESS,
    MIN_SOFTWARE_BRIGHTNESS,
    NAME_REGEX,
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


if __name__ == "__main__":
    unittest.main()
