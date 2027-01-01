# st_config.py

import json
import os
from gi.repository import GLib

THUMB_SIZE_PRESETS = {
    "small": (32, 18, 18),
    "normal": (48, 28, 24),
    "large": (72, 40, 32),
    "huge": (96, 54, 42),
}


class ConfigManager:
    def __init__(self):
        self.config_dir = os.path.join(GLib.get_user_config_dir(), "splittracks")
        os.makedirs(self.config_dir, exist_ok=True)
        self.config_file = os.path.join(self.config_dir, "config.json")

        self.work_dir = os.path.expanduser("~")
        self.export_root = os.path.expanduser("~")
        self.fade_in = 5
        self.fade_out = 3
        self.width = 980
        self.height = 640
        self.paned_pos = 360
        self.x = None
        self.y = None
        self.guide_width = None
        self.guide_height = None
        self.progress_width = 560
        self.progress_height = 160
        self.thumb_size = "normal"
        self.language = "system"
        self.output_format = "mp3_v0"
        self.embed_cover = True
        self.preview_volume = 80
        self.preview_muted = False
        self.dark_theme = False

        self.load()

    def get_thumb_dimensions(self):
        """Возвращает (video_w, video_h, audio_icon_px) для выбранного пресета."""
        return THUMB_SIZE_PRESETS.get(self.thumb_size, THUMB_SIZE_PRESETS["normal"])

    def load(self):
        if not os.path.isfile(self.config_file):
            return
        try:
            with open(self.config_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return
            self.work_dir = data.get("work_dir", self.work_dir)
            self.export_root = data.get("export_root", self.export_root)
            self.fade_in = int(data.get("fade_in", self.fade_in))
            self.fade_out = int(data.get("fade_out", self.fade_out))
            self.width = int(data.get("width", self.width))
            self.height = int(data.get("height", self.height))
            self.paned_pos = int(data.get("paned_pos", self.paned_pos))
            self.progress_width = int(data.get("progress_width", self.progress_width))
            self.progress_height = int(
                data.get("progress_height", self.progress_height)
            )
            if data.get("thumb_size") in THUMB_SIZE_PRESETS:
                self.thumb_size = data["thumb_size"]
            if isinstance(data.get("language"), str) and data["language"]:
                self.language = data["language"]
            if isinstance(data.get("output_format"), str) and data["output_format"]:
                self.output_format = data["output_format"]
            if "embed_cover" in data:
                self.embed_cover = bool(data["embed_cover"])
            if "x" in data and "y" in data:
                self.x = int(data["x"])
                self.y = int(data["y"])
            if "preview_volume" in data:
                self.preview_volume = max(0, min(100, int(data["preview_volume"])))
            if "preview_muted" in data:
                self.preview_muted = bool(data["preview_muted"])
            if "dark_theme" in data:
                self.dark_theme = bool(data["dark_theme"])
            if "guide_width" in data and "guide_height" in data:
                self.guide_width = int(data["guide_width"])
                self.guide_height = int(data["guide_height"])

        except Exception as e:
            print(f"[splittracks] Can't read config.json: {e}")

    def save(self):
        data = {
            "work_dir": self.work_dir,
            "export_root": self.export_root,
            "fade_in": self.fade_in,
            "fade_out": self.fade_out,
            "width": self.width,
            "height": self.height,
            "paned_pos": self.paned_pos,
            "progress_width": self.progress_width,
            "progress_height": self.progress_height,
            "thumb_size": self.thumb_size,
            "language": self.language,
            "output_format": self.output_format,
            "embed_cover": self.embed_cover,
            "preview_volume": self.preview_volume,
            "preview_muted": self.preview_muted,
            "dark_theme": self.dark_theme,
        }
        if self.guide_width is not None and self.guide_height is not None:
            data["guide_width"] = self.guide_width
            data["guide_height"] = self.guide_height
        if self.x is not None and self.y is not None:
            data["x"] = self.x
            data["y"] = self.y
        try:
            with open(self.config_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                f.write("\n")
        except Exception as e:
            print(f"[splittracks] Can't save config.json: {e}")
