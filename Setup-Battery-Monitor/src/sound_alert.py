"""
Offline acoustic alert synthesizer, multi-backend audio player, and desktop notification sender.
Supports PulseAudio/PipeWire (paplay, pw-play), direct ALSA (aplay), ffplay, and notify-send.
"""

import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path
from typing import List, Optional, Tuple

from .config import SOUNDS_DIR

SYSTEM_SOUNDS_FALLBACK = (
    "/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga",
    "/usr/share/sounds/bleep.wav",
)


def _write_tone_wav(dest: Path, notes: List[Tuple[float, float, float]], sample_rate: int = 22050) -> Path:
    """
    Generate a smooth offline PCM 16-bit mono WAV file from (freq_hz, duration_sec, gain) segments.
    Frequency 0.0 generates silence for clean pulsing between notes.
    """
    dest.parent.mkdir(parents=True, exist_ok=True)
    frames = bytearray()
    fade_samples = int(sample_rate * 0.015)

    for freq, dur_sec, gain in notes:
        total_samples = max(1, int(sample_rate * dur_sec))
        for i in range(total_samples):
            if freq <= 0.0:
                sample = 0
            else:
                env = 1.0
                if i < fade_samples:
                    env = i / max(1, fade_samples)
                elif i > total_samples - fade_samples:
                    env = (total_samples - i) / max(1, fade_samples)
                val = math.sin(2.0 * math.pi * freq * (i / sample_rate))
                sample = int(max(-32767, min(32767, val * env * gain * 32767)))
            frames.extend(struct.pack("<h", sample))

    with wave.open(str(dest), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))
    return dest


class SoundAlertEngine:
    """Generates default chimes, plays audio alerts cleanly, and sends desktop notifications."""

    @staticmethod
    def ensure_power_sound(sounds_dir: Path = SOUNDS_DIR) -> Path:
        """Ensure built-in offline AC charger connected chime WAV exists on disk."""
        power_wav = sounds_dir / "power_connected.wav"
        if not power_wav.is_file():
            _write_tone_wav(
                power_wav,
                [
                    (523.25, 0.09, 0.50),  # C5 warm chime start
                    (0.0, 0.02, 0.0),
                    (659.25, 0.09, 0.55),  # E5 ascending
                    (0.0, 0.02, 0.0),
                    (783.99, 0.18, 0.65),  # G5 resolved triad
                ],
            )
        return power_wav

    @classmethod
    def ensure_default_sounds(cls, sounds_dir: Path = SOUNDS_DIR) -> Tuple[Path, Path]:
        """Ensure built-in offline low, critical, and power-connected WAV chime files exist."""
        low_wav = sounds_dir / "low_alert.wav"
        crit_wav = sounds_dir / "critical_alert.wav"

        if not low_wav.is_file():
            _write_tone_wav(
                low_wav,
                [
                    (587.33, 0.14, 0.55),  # D5
                    (0.0, 0.05, 0.0),
                    (783.99, 0.22, 0.60),  # G5
                ],
            )
        if not crit_wav.is_file():
            _write_tone_wav(
                crit_wav,
                [
                    (880.0, 0.14, 0.80),   # A5 urgent pulse 1
                    (0.0, 0.06, 0.0),
                    (880.0, 0.14, 0.85),   # A5 urgent pulse 2
                    (0.0, 0.06, 0.0),
                    (1046.5, 0.24, 0.90),  # C6 urgent pulse 3
                ],
            )
        cls.ensure_power_sound(sounds_dir)
        return low_wav, crit_wav

    @classmethod
    def resolve_sound_file(cls, level: str, custom_path: str = "") -> Optional[Path]:
        """Resolve a user-configured sound file or fall back to built-in synthesized WAV."""
        if custom_path:
            candidate = Path(custom_path).expanduser()
            if candidate.is_file():
                return candidate
        if level == "power":
            power_wav = cls.ensure_power_sound()
            if power_wav.is_file():
                return power_wav
        low_wav, crit_wav = cls.ensure_default_sounds()
        built_in = crit_wav if level == "critical" else low_wav
        if built_in.is_file():
            return built_in
        for sys_path in SYSTEM_SOUNDS_FALLBACK:
            p = Path(sys_path)
            if p.is_file():
                return p
        return None

    @staticmethod
    def play_file(sound_file: Path, volume_percent: int = 85, rings: int = 1) -> bool:
        """Play sound_file synchronously via PulseAudio, PipeWire, ALSA, or ffplay."""
        vol_pct = max(10, min(100, volume_percent))
        pa_vol = str(int((vol_pct / 100.0) * 65536))
        pw_vol = f"{vol_pct / 100.0:.2f}"
        file_str = str(sound_file)

        backends: List[List[str]] = []
        if shutil.which("paplay"):
            backends.append(["paplay", f"--volume={pa_vol}", file_str])
        if shutil.which("pw-play"):
            backends.append(["pw-play", f"--volume={pw_vol}", file_str])
        if shutil.which("aplay") and sound_file.suffix.lower() == ".wav":
            backends.append(["aplay", "-q", file_str])
        if shutil.which("canberra-gtk-play"):
            backends.append(["canberra-gtk-play", "-f", file_str])
        if shutil.which("ffplay"):
            backends.append(["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", file_str])

        for _ in range(max(1, rings)):
            played = False
            for cmd in backends:
                try:
                    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, check=False)
                    if res.returncode == 0:
                        played = True
                        break
                except Exception:
                    continue
            if not played:
                return False
        return True

    @staticmethod
    def notify(title: str, body: str, urgency: str = "normal", icon_name: Optional[str] = None) -> bool:
        """Send an offline desktop notification via notify-send if available."""
        if not shutil.which("notify-send"):
            return False
        icon = icon_name or ("battery-caution" if urgency == "critical" else "battery-low")
        try:
            res = subprocess.run(
                ["notify-send", "-u", urgency, "-i", icon, "-a", "Battery Monitor", title, body],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
            return res.returncode == 0
        except Exception:
            return False
