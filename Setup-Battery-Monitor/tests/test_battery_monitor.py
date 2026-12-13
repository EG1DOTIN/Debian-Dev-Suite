"""
Automated offline unit tests for Setup-Battery-Monitor.
Covers config clamping/persistence, WAV tone synthesis, single-notification
in-place replacement, daemon hysteresis/cooldown state transitions, and CLI --init.
"""

import contextlib
import io
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from src import (  # noqa: E402
    BatteryConfig,
    BatteryMonitorDaemon,
    BatteryStatus,
    ConfigManager,
    SoundAlertEngine,
)
from src.cli import build_parser, run_cli  # noqa: E402


class TestConfigManager(unittest.TestCase):
    """Validate threshold clamping and atomic 0600 JSON persistence."""

    def test_clamping_and_roundtrip_save_load(self) -> None:
        cfg = BatteryConfig(low_threshold=10, critical_threshold=15, volume_percent=500).clamped()
        self.assertEqual(cfg.critical_threshold, 15)
        self.assertGreaterEqual(cfg.low_threshold, 17)
        self.assertEqual(cfg.volume_percent, 100)

        with tempfile.TemporaryDirectory() as td:
            cfg_path = Path(td) / "config.json"
            self.assertTrue(ConfigManager.save(cfg, cfg_path))
            self.assertEqual(stat.S_IMODE(cfg_path.stat().st_mode), 0o600)
            loaded = ConfigManager.load(cfg_path)
            self.assertEqual(loaded.low_threshold, cfg.low_threshold)
            self.assertEqual(loaded.critical_threshold, cfg.critical_threshold)
            self.assertEqual(loaded.volume_percent, cfg.volume_percent)


class TestSoundAlertEngine(unittest.TestCase):
    """Validate offline WAV synthesis and single-notification replacement behavior."""

    def setUp(self) -> None:
        SoundAlertEngine._last_notification_id = None
        SoundAlertEngine._replace_id_supported = None

    def tearDown(self) -> None:
        SoundAlertEngine._last_notification_id = None
        SoundAlertEngine._replace_id_supported = None

    def test_offline_wav_synthesis(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sounds_dir = Path(td)
            low_wav, crit_wav = SoundAlertEngine.ensure_default_sounds(sounds_dir)
            power_wav = sounds_dir / "power_connected.wav"
            for wav_path in (low_wav, crit_wav, power_wav):
                self.assertTrue(wav_path.is_file())
                self.assertGreater(wav_path.stat().st_size, 1000)
                with wave.open(str(wav_path), "rb") as wf:
                    self.assertEqual(wf.getnchannels(), 1)
                    self.assertGreater(wf.getnframes(), 0)

    def test_single_notification_inplace_replacement(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            os.chmod(td, 0o700)
            calls = []

            def fake_run(cmd, **_kwargs):
                calls.append(cmd)
                if cmd[:2] == ["notify-send", "--help"]:
                    return subprocess.CompletedProcess(
                        cmd,
                        0,
                        stdout="  -p, --print-id\n  -r, --replace-id=REPLACE_ID\n",
                        stderr="",
                    )
                return subprocess.CompletedProcess(cmd, 0, stdout="42\n", stderr="")

            with patch.dict(os.environ, {"XDG_RUNTIME_DIR": td}), \
                 patch.object(shutil, "which", return_value="/usr/bin/notify-send"), \
                 patch.object(subprocess, "run", side_effect=fake_run):
                self.assertTrue(SoundAlertEngine.notify("CRITICAL BATTERY: 10% Remaining!", "Plug in", urgency="critical"))
                self.assertTrue(SoundAlertEngine.notify("CRITICAL BATTERY: 9% Remaining!", "Plug in", urgency="critical"))
                self.assertTrue(SoundAlertEngine.notify("AC Power Connected (9%)", "Charging", urgency="low"))

            notify_calls = [c for c in calls if c[:2] != ["notify-send", "--help"]]
            self.assertEqual(len(notify_calls), 3)
            self.assertIn("-p", notify_calls[0])
            self.assertNotIn("-r", notify_calls[0])
            self.assertEqual(notify_calls[1][notify_calls[1].index("-r") + 1], "42")
            self.assertEqual(notify_calls[2][notify_calls[2].index("-r") + 1], "42")
            self.assertIn("string:x-canonical-private-synchronous:battery-monitor", notify_calls[0])

    def test_stale_replace_id_retries_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            os.chmod(td, 0o700)
            calls = []

            def fake_run(cmd, **_kwargs):
                calls.append(cmd)
                if cmd[:2] == ["notify-send", "--help"]:
                    return subprocess.CompletedProcess(
                        cmd,
                        0,
                        stdout="  -p, --print-id\n  -r, --replace-id=REPLACE_ID\n",
                        stderr="",
                    )
                if "-r" in cmd and cmd[cmd.index("-r") + 1] == "999":
                    return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="rejected")
                return subprocess.CompletedProcess(cmd, 0, stdout="77\n", stderr="")

            with patch.dict(os.environ, {"XDG_RUNTIME_DIR": td}), \
                 patch.object(shutil, "which", return_value="/usr/bin/notify-send"), \
                 patch.object(subprocess, "run", side_effect=fake_run):
                SoundAlertEngine._last_notification_id = 999
                self.assertTrue(SoundAlertEngine.notify("Low Battery Warning: 20% Remaining", "Connect AC"))

            notify_calls = [c for c in calls if c[:2] != ["notify-send", "--help"]]
            self.assertEqual(len(notify_calls), 2)
            self.assertIn("-r", notify_calls[0])
            self.assertNotIn("-r", notify_calls[1])
            self.assertEqual(SoundAlertEngine._last_notification_id, 77)

    def test_legacy_notify_send_without_replace_id_support(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            os.chmod(td, 0o700)
            ok = subprocess.CompletedProcess(["notify-send"], 0, stdout="", stderr="")
            with patch.dict(os.environ, {"XDG_RUNTIME_DIR": td}), \
                 patch.object(shutil, "which", return_value="/usr/bin/notify-send"), \
                 patch.object(subprocess, "run", return_value=ok) as mock_run:
                self.assertTrue(SoundAlertEngine.notify("Legacy", "Fallback"))
                sent_cmd = mock_run.call_args_list[-1].args[0]
                self.assertNotIn("-p", sent_cmd)
                self.assertNotIn("-r", sent_cmd)


class TestBatteryMonitorDaemon(unittest.TestCase):
    """Validate real BatteryMonitorDaemon state transitions, hysteresis, and CLI --init."""

    def test_hysteresis_and_ac_transition(self) -> None:
        cfg = BatteryConfig(low_threshold=25, critical_threshold=10, critical_repeat_sec=60)
        daemon = BatteryMonitorDaemon(cfg)
        events = []

        def mk(cap: int, st: str = "Discharging", ac: bool = False) -> BatteryStatus:
            return BatteryStatus(True, [], cap, st, ac, 8.5, True, "enabled")

        def record_notify(title: str, _body: str, urgency: str = "normal", **_kwargs) -> bool:
            events.append((urgency, title))
            return True

        with patch.object(ConfigManager, "load", return_value=cfg), \
             patch.object(SoundAlertEngine, "notify", side_effect=record_notify), \
             patch.object(SoundAlertEngine, "resolve_sound_file", return_value=Path("/tmp/fake.wav")), \
             patch.object(SoundAlertEngine, "play_file", return_value=True):
            # Booting on AC must not trigger false plug-in chime
            self.assertEqual(daemon.evaluate_once(mk(80, st="Charging", ac=True), now=5), "charging")
            self.assertEqual(daemon.evaluate_once(mk(50), now=10), "ok")
            self.assertEqual(daemon.evaluate_once(mk(25), now=20), "low-alert")
            self.assertEqual(daemon.evaluate_once(mk(24), now=30), "low-cooldown")
            self.assertEqual(daemon.evaluate_once(mk(10), now=40), "critical-alert")
            self.assertEqual(daemon.evaluate_once(mk(9), now=50), "critical-cooldown")
            self.assertEqual(daemon.evaluate_once(mk(8), now=120), "critical-alert")
            self.assertEqual(daemon.evaluate_once(mk(9, st="Charging", ac=True), now=130), "ac-connected")
            self.assertEqual(daemon.evaluate_once(mk(10, st="Charging", ac=True), now=135), "charging")
            self.assertEqual(daemon.evaluate_once(mk(24, st="Discharging", ac=False), now=140), "low-alert")

        self.assertEqual([u for u, _ in events], ["normal", "critical", "critical", "low", "normal"])

    def test_cli_init_initializes_config_and_sounds(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg_file = Path(td) / "config.json"
            sounds_dir = Path(td) / "sounds"
            parser = build_parser()
            args = parser.parse_args(["--init"])

            with patch("src.cli.CONFIG_FILE", cfg_file), \
                 patch.object(ConfigManager, "load", return_value=BatteryConfig()) as mock_load, \
                 patch.object(ConfigManager, "save", return_value=True) as mock_save, \
                 patch.object(SoundAlertEngine, "ensure_default_sounds", return_value=(sounds_dir / "low.wav", sounds_dir / "crit.wav")) as mock_sounds, \
                 contextlib.redirect_stdout(io.StringIO()):
                run_cli(args)

            mock_load.assert_called()
            mock_save.assert_called_once()
            mock_sounds.assert_called_once()


if __name__ == "__main__":
    unittest.main()
