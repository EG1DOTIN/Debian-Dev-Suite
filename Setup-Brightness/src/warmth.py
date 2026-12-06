"""
Night-light color-temperature to RGB gamma multiplier conversion.
"""

from typing import Tuple


class WarmthEngine:
    """Calculates RGB gamma multipliers for night-light warmth (3000K-6500K)."""

    @staticmethod
    def warmth_to_rgb(warmth_pct: int) -> Tuple[float, float, float]:
        """
        Convert a warmth percentage (0-100%) to RGB gamma multipliers:
            0%   -> 6500K (Daylight / Neutral): (1.0, 1.0, 1.0)
            50%  -> ~4500K (Gentle Evening):    (1.0, 0.87, 0.71)
            100% -> ~3000K (Candle / Night):    (1.0, 0.74, 0.42)
        """
        w = max(0, min(100, warmth_pct)) / 100.0
        r = 1.0
        g = round(1.0 - (0.26 * w), 3)
        b = round(1.0 - (0.58 * w), 3)
        return (r, g, b)
