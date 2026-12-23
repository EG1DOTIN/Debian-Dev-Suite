"""
Stateful battery level monitor implementing Low/Critical hysteresis and anti-spam cooldowns.
"""

import signal
import sys
import time
from typing import Optional

from .battery_reader import BatteryReader, BatteryStatus
from .config import BatteryConfig, ConfigManager
from .sound_alert import SoundAlertEngine


class BatteryMonitorDaemon:
    """Polls sysfs battery levels and fires customized sound + desktop alerts."""

    def __init__(self, config: Optional[BatteryConfig] = None):
        self.config = config or ConfigManager.load()
        self._running = True
        self._last_low_alert_ts: float = 0.0
        self._last_critical_alert_ts: float = 0.0
        self._low_notified_this_cycle: bool = False
        self._prev_ac_online: Optional[bool] = None

    def evaluate_once(self, status: Optional[BatteryStatus] = None, now: Optional[float] = None) -> str:
        """
        Inspect current battery snapshot and trigger Low, Critical, or AC-Connected alerts.
        Returns one of: 'no-battery', 'ac-connected', 'charging', 'ok', 'low-alert',
        'low-cooldown', 'critical-alert', 'critical-cooldown'.
        """
        self.config = ConfigManager.load()
        snap = status or BatteryReader.read(include_tlp=False)
        ts = time.monotonic() if now is None else now

        if not snap.has_battery or snap.capacity is None:
            return "no-battery"

        just_plugged_in = (self._prev_ac_online is False) and snap.ac_online
        self._prev_ac_online = snap.ac_online

        # Reset cycle memory immediately when charger is connected or state leaves Discharging
        if snap.state != "Discharging" or snap.ac_online:
            self._low_notified_this_cycle = False
            self._last_low_alert_ts = 0.0
            self._last_critical_alert_ts = 0.0
            if just_plugged_in:
                self._trigger_power_connected(snap.capacity)
                return "ac-connected"
            return "charging"

        cap = snap.capacity

        # Reset low latch once battery recovers above hysteresis buffer
        if cap >= self.config.low_threshold + 2:
            self._low_notified_this_cycle = False
            self._last_low_alert_ts = 0.0
            self._last_critical_alert_ts = 0.0
            return "ok"

        # Critical threshold takes priority (default <= 10%)
        if cap <= self.config.critical_threshold:
            if (ts - self._last_critical_alert_ts) >= self.config.critical_repeat_sec or self._last_critical_alert_ts == 0.0:
                self._trigger_alert("critical", cap)
                self._last_critical_alert_ts = ts
                return "critical-alert"
            return "critical-cooldown"

        # Low threshold band (default <= 20% or 25% and > critical_threshold)
        if cap <= self.config.low_threshold:
            if not self._low_notified_this_cycle:
                self._trigger_alert("low", cap)
                self._low_notified_this_cycle = True
                self._last_low_alert_ts = ts
                return "low-alert"
            if self.config.low_repeat_sec > 0 and (ts - self._last_low_alert_ts) >= self.config.low_repeat_sec:
                self._trigger_alert("low", cap)
                self._last_low_alert_ts = ts
                return "low-alert"
            return "low-cooldown"

        return "ok"

    def _trigger_alert(self, level: str, capacity: int) -> None:
        """Deliver desktop notification and acoustic alarm for Low or Critical level."""
        if level == "critical":
            title = f"CRITICAL BATTERY: {capacity}% Remaining!"
            body = "Plug in your charger immediately to prevent data loss or forced shutdown."
            urgency = "critical"
            custom = self.config.critical_sound_path
            rings = self.config.critical_ring_count
        else:
            title = f"Low Battery Warning: {capacity}% Remaining"
            body = f"Battery dropped below {self.config.low_threshold}%. Connect AC power soon."
            urgency = "normal"
            custom = self.config.low_sound_path
            rings = 1

        if self.config.enable_notifications:
            SoundAlertEngine.notify(title, body, urgency=urgency)

        if self.config.enable_sound:
            sound_file = SoundAlertEngine.resolve_sound_file(level, custom_path=custom)
            if sound_file:
                SoundAlertEngine.play_file(sound_file, volume_percent=self.config.volume_percent, rings=rings)

    def _trigger_power_connected(self, capacity: Optional[int]) -> None:
        """Play pleasant chime and optional desktop notification when AC power connects."""
        pct_text = f" ({capacity}%)" if capacity is not None else ""
        if self.config.enable_notifications and self.config.enable_power_connected_sound:
            SoundAlertEngine.notify(
                f"AC Power Connected{pct_text}",
                "Charger plugged in — battery charging.",
                urgency="low",
                icon_name="battery-good-charging",
            )

        if self.config.enable_sound and self.config.enable_power_connected_sound:
            sound_file = SoundAlertEngine.resolve_sound_file("power", custom_path=self.config.power_sound_path)
            if sound_file:
                SoundAlertEngine.play_file(sound_file, volume_percent=self.config.volume_percent, rings=1)

    def run_forever(self) -> None:
        """Run periodic battery polling loop with 1-second AC plug-in edge detection."""
        def _stop_handler(_signum, _frame):
            self._running = False

        signal.signal(signal.SIGTERM, _stop_handler)
        signal.signal(signal.SIGINT, _stop_handler)

        SoundAlertEngine.ensure_default_sounds()
        while self._running:
            try:
                self.evaluate_once()
            except Exception as exc:
                print(f"[battery-monitor] evaluate error: {exc}", file=sys.stderr)
            sleep_sec = max(5, self.config.poll_interval_sec)
            for _ in range(sleep_sec):
                if not self._running:
                    break
                time.sleep(1)
                ac_now = BatteryReader.read_ac_online_fast()
                if ac_now is not None and self._prev_ac_online is not None and ac_now != self._prev_ac_online:
                    break
