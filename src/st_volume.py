# st_volume.py

import re
import shutil
import subprocess


def get_system_master_volume() -> tuple[int, bool]:
    """Return (volume_percent 0..100, is_muted) from the OS master audio sink."""
    if shutil.which("pactl"):
        try:
            v_res = subprocess.run(
                ["pactl", "get-sink-volume", "@DEFAULT_SINK@"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            m_res = subprocess.run(
                ["pactl", "get-sink-mute", "@DEFAULT_SINK@"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            if v_res.returncode == 0:
                m_vol = re.search(r"(\d+)%", v_res.stdout)
                vol = int(m_vol.group(1)) if m_vol else 80
                muted = (
                    "yes" in m_res.stdout.lower() if m_res.returncode == 0 else False
                )
                return max(0, min(150, vol)), muted
        except Exception:
            pass

    if shutil.which("wpctl"):
        try:
            res = subprocess.run(
                ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            if res.returncode == 0:
                m_vol = re.search(r"Volume:\s*([0-9.]+)", res.stdout)
                vol = int(round(float(m_vol.group(1)) * 100)) if m_vol else 80
                muted = "[MUTED]" in res.stdout
                return max(0, min(150, vol)), muted
        except Exception:
            pass

    if shutil.which("amixer"):
        try:
            res = subprocess.run(
                ["amixer", "sget", "Master"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            if res.returncode == 0:
                m_vol = re.search(r"\[(\d+)%\]", res.stdout)
                vol = int(m_vol.group(1)) if m_vol else 80
                muted = "[off]" in res.stdout.lower()
                return max(0, min(100, vol)), muted
        except Exception:
            pass

    return 80, False


def adjust_system_master_volume(delta: int) -> tuple[int, bool]:
    """Adjust OS master volume by delta percent (e.g. +5 or -5) and return new state."""
    step = abs(int(delta))
    sign = "+" if delta >= 0 else "-"

    if shutil.which("pactl"):
        if delta > 0:
            subprocess.run(
                ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "0"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2,
            )
        subprocess.run(
            ["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{sign}{step}%"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
        return get_system_master_volume()

    if shutil.which("wpctl"):
        if delta > 0:
            subprocess.run(
                ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2,
            )
        subprocess.run(
            [
                "wpctl",
                "set-volume",
                "-l",
                "1.0",
                "@DEFAULT_AUDIO_SINK@",
                f"{step}%{sign}",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
        return get_system_master_volume()

    if shutil.which("amixer"):
        if delta > 0:
            subprocess.run(
                ["amixer", "-q", "sset", "Master", "unmute"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2,
            )
        subprocess.run(
            ["amixer", "-q", "sset", "Master", f"{step}%{sign}"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
        return get_system_master_volume()

    return get_system_master_volume()


def toggle_system_master_mute() -> tuple[int, bool]:
    """Toggle OS master mute state and return new (volume_percent, is_muted)."""
    if shutil.which("pactl"):
        subprocess.run(
            ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
        return get_system_master_volume()

    if shutil.which("wpctl"):
        subprocess.run(
            ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
        return get_system_master_volume()

    if shutil.which("amixer"):
        subprocess.run(
            ["amixer", "-q", "sset", "Master", "toggle"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
        return get_system_master_volume()

    return get_system_master_volume()
