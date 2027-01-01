# st_player.py

import os
import shlex
import signal
import subprocess
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk

from st_core import format_hhmmss, get_media_duration, is_video_media, to_seconds
from st_deps import get_missing_ffmpeg_tools, prompt_install_ffmpeg
from st_dialogs import build_modern_dialog
from st_i18n import _
from st_volume import (
    adjust_system_master_volume,
    get_system_master_volume,
    toggle_system_master_mute,
)


class PlayerMixin:

    def _init_player_state(self):
        self.preview_proc = None
        self.external_player_proc = None
        self._preview_elapsed = 0.0
        self._preview_total = 0.0
        self._preview_base_start = 0.0
        self._preview_paused = False
        self._preview_seeking = False
        self._preview_label = ""
        self._preview_is_full_media = False
        self._preview_volume, self._preview_muted = get_system_master_volume()

    def _build_player_bar(self) -> Gtk.Box:
        self.preview_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)

        self.btn_play_pause = Gtk.Button()
        self.btn_play_pause.set_can_focus(False)
        self.btn_play_pause.set_valign(Gtk.Align.CENTER)
        self.img_play_pause = Gtk.Image.new_from_icon_name(
            "media-playback-start-symbolic", Gtk.IconSize.BUTTON
        )
        self.btn_play_pause.set_image(self.img_play_pause)
        self.btn_play_pause.connect("clicked", self._on_play_pause_clicked)
        self.preview_box.pack_start(self.btn_play_pause, False, False, 0)

        self.btn_stop_preview = Gtk.Button()
        self.btn_stop_preview.set_can_focus(False)
        self.btn_stop_preview.set_valign(Gtk.Align.CENTER)
        self.btn_stop_preview.set_image(
            Gtk.Image.new_from_icon_name(
                "media-playback-stop-symbolic", Gtk.IconSize.BUTTON
            )
        )
        self.btn_stop_preview.connect("clicked", lambda _btn: self.stop_preview())
        self.preview_box.pack_start(self.btn_stop_preview, False, False, 0)

        self.lbl_preview_title = Gtk.Label(xalign=0)
        self.lbl_preview_title.set_ellipsize(3)
        self.lbl_preview_title.set_max_width_chars(24)
        self.lbl_preview_title.set_has_tooltip(True)
        self.lbl_preview_title.connect(
            "query-tooltip", self._on_preview_title_query_tooltip
        )
        self.preview_box.pack_start(self.lbl_preview_title, False, False, 0)

        self.preview_scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, 0, 100, 1
        )
        self.preview_scale.get_style_context().add_class("player-seek")
        self.preview_scale.set_can_focus(False)
        self.preview_scale.set_increments(5, 15)
        self.preview_scale.set_draw_value(False)
        self.preview_scale.set_hexpand(True)
        self.preview_scale.connect("button-press-event", self._on_scale_press)
        self.preview_scale.connect("button-release-event", self._on_scale_release)
        self.preview_scale.connect("value-changed", self._on_scale_value_changed)
        self.preview_box.pack_start(self.preview_scale, True, True, 0)

        self.lbl_preview_time = Gtk.Label(label="00:00 / 00:00 [00:00:00]")
        self.preview_box.pack_start(self.lbl_preview_time, False, False, 0)

        self.preview_box.pack_start(self._build_volume_widget(), False, False, 2)

        return self.preview_box

    def _build_volume_widget(self) -> Gtk.Box:
        vol_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        vol_box.set_valign(Gtk.Align.CENTER)

        self.btn_mute = Gtk.Button()
        self.btn_mute.set_can_focus(False)
        self.btn_mute.set_relief(Gtk.ReliefStyle.NONE)
        self.btn_mute.set_valign(Gtk.Align.CENTER)
        self.btn_mute.add_events(Gdk.EventMask.SCROLL_MASK)

        inner_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.img_volume = Gtk.Image.new_from_icon_name(
            "audio-volume-high-symbolic", Gtk.IconSize.BUTTON
        )
        self.lbl_volume = Gtk.Label(label="80%")
        self.lbl_volume.set_width_chars(4)
        self.lbl_volume.set_xalign(1.0)

        inner_box.pack_start(self.img_volume, False, False, 0)
        inner_box.pack_start(self.lbl_volume, False, False, 0)
        self.btn_mute.add(inner_box)
        self.btn_mute.connect("clicked", lambda _b: self._toggle_preview_mute())
        self.btn_mute.connect("scroll-event", self._on_volume_scroll)
        vol_box.pack_start(self.btn_mute, False, False, 0)

        self._update_volume_ui()
        return vol_box

    def _on_volume_scroll(self, _widget, event):
        if event.direction == Gdk.ScrollDirection.UP:
            self._adjust_preview_volume(5)
            return True
        if event.direction == Gdk.ScrollDirection.DOWN:
            self._adjust_preview_volume(-5)
            return True
        if event.direction == Gdk.ScrollDirection.SMOOTH:
            _ok, _dx, dy = event.get_scroll_deltas()
            if dy < 0:
                self._adjust_preview_volume(5)
            elif dy > 0:
                self._adjust_preview_volume(-5)
            return True
        return False

    def _update_volume_ui(self):
        if not hasattr(self, "lbl_volume"):
            return

        if self._preview_muted or self._preview_volume == 0:
            icon_name = "audio-volume-muted-symbolic"
            vol_text = "Mute" if self._preview_muted else "0%"
            tip = f"{_('Mute')}: {_('On')} (M)"
        elif self._preview_volume < 35:
            icon_name = "audio-volume-low-symbolic"
            vol_text = f"{self._preview_volume}%"
            tip = f"{_('Volume')}: {self._preview_volume}% (+/-, M)"
        elif self._preview_volume < 75:
            icon_name = "audio-volume-medium-symbolic"
            vol_text = f"{self._preview_volume}%"
            tip = f"{_('Volume')}: {self._preview_volume}% (+/-, M)"
        else:
            icon_name = "audio-volume-high-symbolic"
            vol_text = f"{self._preview_volume}%"
            tip = f"{_('Volume')}: {self._preview_volume}% (+/-, M)"

        self.img_volume.set_from_icon_name(icon_name, Gtk.IconSize.BUTTON)
        self.lbl_volume.set_text(vol_text)
        self.btn_mute.set_tooltip_text(tip)

        if hasattr(self, "mi_mute") and not getattr(self, "_syncing_mute_menu", False):
            self._syncing_mute_menu = True
            try:
                self.mi_mute.set_active(self._preview_muted)
            finally:
                self._syncing_mute_menu = False

    def _refresh_system_volume_ui(self):
        self._preview_volume, self._preview_muted = get_system_master_volume()
        self._update_volume_ui()

    def _adjust_preview_volume(self, delta: int):
        self._preview_volume, self._preview_muted = adjust_system_master_volume(delta)
        self._update_volume_ui()

    def _toggle_preview_mute(self):
        self._preview_volume, self._preview_muted = toggle_system_master_mute()
        self._update_volume_ui()

    def _on_preview_title_query_tooltip(self, widget, _x, _y, _kb, tooltip):
        if not self._preview_label:
            return False
        layout = widget.get_layout()
        if layout and layout.is_ellipsized():
            tooltip.set_text(self._preview_label)
            return True
        return False

    def _terminate_proc_group(self, proc):
        if proc and proc.poll() is None:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            except Exception:
                try:
                    proc.terminate()
                except Exception:
                    pass

    def stop_external_player(self):
        self._terminate_proc_group(self.external_player_proc)
        self.external_player_proc = None

    def stop_all_playback(self):
        self.stop_preview()
        self.stop_external_player()

    def _resolve_player_argv(self, media_path):
        """Resolve system default media player command for Popen."""
        content_type, _uncertain = Gio.content_type_guess(media_path, None)
        app_info = (
            Gio.AppInfo.get_default_for_type(content_type, False)
            if content_type
            else None
        )
        if app_info:
            cmd_line = app_info.get_commandline()
            if cmd_line:
                parts = []
                replaced = False
                for token in shlex.split(cmd_line):
                    if token in ("%f", "%F", "%u", "%U"):
                        parts.append(media_path)
                        replaced = True
                    elif token.startswith("%"):
                        continue
                    else:
                        parts.append(token)
                if not replaced:
                    parts.append(media_path)
                return parts
        return ["xdg-open", media_path]

    def _play_audio_file_builtin(self, media_path):
        """Play a full audio media file inside the built-in bottom player bar."""
        if "ffplay" in get_missing_ffmpeg_tools():
            prompt_install_ffmpeg(self, build_modern_dialog, _)
            return

        self.stop_all_playback()
        dur = get_media_duration(media_path)
        if not dur or dur <= 0:
            dur = 1

        self.current_media = media_path
        self._preview_base_start = 0.0
        self._preview_elapsed = 0.0
        self._preview_total = float(dur)
        self._preview_label = os.path.basename(media_path)
        self._preview_paused = True
        self._preview_is_full_media = True

        self.lbl_preview_title.set_text(self._preview_label)
        self.preview_scale.set_range(0.0, self._preview_total)
        self._update_preview_ui()
        self._set_preview_active(True)

        try:
            self._spawn_ffplay_at(0.0)
            GLib.timeout_add(250, self._poll_preview_proc)
        except OSError as e:
            self.show_dialog(Gtk.MessageType.ERROR, _("Preview Error"), str(e))

    def _play_media_file(self, media_path):
        if not media_path or not os.path.isfile(media_path):
            return

        if not is_video_media(media_path):
            self._play_audio_file_builtin(media_path)
            return

        self.stop_all_playback()
        argv = self._resolve_player_argv(media_path)
        try:
            self.external_player_proc = subprocess.Popen(
                argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError as e:
            self.show_dialog(Gtk.MessageType.ERROR, _("Preview Error"), str(e))

    def on_media_preview(self, treeview, path, _column):
        row = self.files_store[path]
        self._play_media_file(row[4])

    @staticmethod
    def _format_mmss(sec):
        sec = max(0, int(sec))
        return f"{sec // 60:02d}:{sec % 60:02d}"

    def _format_player_time_label(self, offset_sec: float) -> str:
        cur_str = self._format_mmss(offset_sec)
        tot_str = self._format_mmss(self._preview_total)
        abs_str = format_hhmmss(int(round(self._preview_base_start + offset_sec)))
        return f"{cur_str} / {tot_str} [{abs_str}]"

    def _spawn_ffplay_at(self, offset_in_track: float):
        """Launch ffplay at the given offset inside the active track or audio file."""
        self._terminate_proc_group(self.preview_proc)
        self.preview_proc = None

        rem = max(0.5, self._preview_total - offset_in_track)
        abs_start = self._preview_base_start + offset_in_track

        fade_in = (
            int(self.spin_fade_in.get_value())
            if (hasattr(self, "spin_fade_in") and not self._preview_is_full_media)
            else 0
        )
        fade_out = (
            int(self.spin_fade_out.get_value())
            if (hasattr(self, "spin_fade_out") and not self._preview_is_full_media)
            else 0
        )

        af_filters = []
        if fade_in > 0 and offset_in_track < fade_in:
            rem_fade_in = min(rem, fade_in - offset_in_track)
            af_filters.append(f"afade=t=in:st=0:d={rem_fade_in:.2f}")

        if fade_out > 0 and self._preview_total > fade_out:
            fade_out_start_in_track = self._preview_total - fade_out
            rel_fo_start = max(0.0, fade_out_start_in_track - offset_in_track)
            actual_fo_dur = min(rem - rel_fo_start, float(fade_out))
            if actual_fo_dur > 0.05:
                af_filters.append(
                    f"afade=t=out:st={rel_fo_start:.2f}:d={actual_fo_dur:.2f}"
                )

        cmd = [
            "ffplay",
            "-nodisp",
            "-vn",
            "-autoexit",
            "-loglevel",
            "error",
            "-ss",
            f"{abs_start:.2f}",
            "-t",
            f"{rem:.2f}",
        ]
        if af_filters:
            cmd.extend(["-af", "asetpts=PTS-STARTPTS," + ",".join(af_filters)])
        cmd.append(self.current_media)

        self.preview_proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        self._preview_paused = False
        self.img_play_pause.set_from_icon_name(
            "media-playback-pause-symbolic", Gtk.IconSize.BUTTON
        )

    def _update_preview_ui(self):
        if not self._preview_seeking:
            self.lbl_preview_time.set_text(
                self._format_player_time_label(self._preview_elapsed)
            )
            self.preview_scale.set_value(self._preview_elapsed)

    def _on_play_pause_clicked(self, _btn):
        if not self.current_media or self._preview_total <= 0:
            return
        if self._preview_paused:
            if "ffplay" in get_missing_ffmpeg_tools():
                prompt_install_ffmpeg(self, build_modern_dialog, _)
                return
            self.stop_external_player()

            if self._preview_elapsed >= self._preview_total - 0.5:
                if getattr(self, "_edit_mode", False) and not self._preview_is_full_media:
                    fade_out = (
                        int(self.spin_fade_out.get_value())
                        if hasattr(self, "spin_fade_out")
                        else 0
                    )
                    rewind_sec = float(fade_out) + 2.0 if fade_out > 0 else 5.0
                    self._preview_elapsed = max(0.0, self._preview_total - rewind_sec)
                else:
                    self._preview_elapsed = 0.0
                self._update_preview_ui()

            try:
                self._spawn_ffplay_at(self._preview_elapsed)
                GLib.timeout_add(250, self._poll_preview_proc)
            except OSError as e:
                self.show_dialog(Gtk.MessageType.ERROR, _("Preview Error"), str(e))
        else:
            self._terminate_proc_group(self.preview_proc)
            self.preview_proc = None
            self._preview_paused = True
            self.img_play_pause.set_from_icon_name(
                "media-playback-start-symbolic", Gtk.IconSize.BUTTON
            )

        if not self._preview_is_full_media and len(self.tracks_store) > 0:
            self._focus_tracks_tree()

    def _on_scale_press(self, _widget, _event):
        self._preview_seeking = True
        return False

    def _on_scale_value_changed(self, widget):
        if self._preview_seeking:
            pos = max(0.0, min(self._preview_total, widget.get_value()))
            self.lbl_preview_time.set_text(self._format_player_time_label(pos))

    def _on_scale_release(self, widget, _event):
        self._preview_seeking = False
        self._seek_preview_to(widget.get_value())
        if not self._preview_is_full_media and len(self.tracks_store) > 0:
            self.tracks_tree.grab_focus()
        return False

    def _seek_preview_to(self, new_pos: float):
        if not self.preview_box.get_sensitive() or self._preview_total <= 0:
            return
        new_pos = max(0.0, min(self._preview_total, new_pos))
        self._preview_elapsed = new_pos
        self._update_preview_ui()
        if not self._preview_paused and self.current_media:
            try:
                self._spawn_ffplay_at(new_pos)
            except OSError as e:
                self.show_dialog(Gtk.MessageType.ERROR, _("Preview Error"), str(e))

    def _load_track_to_preview(self, treeiter):
        """Load selected track metadata into the player bar without auto-starting."""
        if (
            not treeiter
            or not self.current_media
            or not os.path.isfile(self.current_media)
        ):
            self._set_preview_active(False)
            return

        row = self.tracks_store[treeiter]
        track_num, start_time, end_time, _artist, title = (
            row[0],
            row[1],
            row[2],
            row[3],
            row[4],
        )
        start_sec = float(to_seconds(start_time))
        duration = float(max(1, to_seconds(end_time) - to_seconds(start_time)))

        self._preview_base_start = start_sec
        self._preview_elapsed = 0.0
        self._preview_total = duration
        self._preview_label = f"{track_num}. {title}"
        self._preview_paused = True
        self._preview_is_full_media = False

        self.lbl_preview_title.set_text(self._preview_label)
        self.preview_scale.set_range(0.0, duration)
        self.img_play_pause.set_from_icon_name(
            "media-playback-start-symbolic", Gtk.IconSize.BUTTON
        )
        self._update_preview_ui()
        self._set_preview_active(True)

    def on_track_preview(self, treeview, path, _column):
        if not self.current_media or not os.path.isfile(self.current_media):
            return
        if "ffplay" in get_missing_ffmpeg_tools():
            prompt_install_ffmpeg(self, build_modern_dialog, _)
            return

        self.stop_external_player()
        treeiter = self.tracks_store.get_iter(path)
        self._load_track_to_preview(treeiter)

        try:
            self._spawn_ffplay_at(0.0)
            GLib.timeout_add(250, self._poll_preview_proc)
        except OSError as e:
            self.show_dialog(Gtk.MessageType.ERROR, _("Preview Error"), str(e))

    def _set_preview_active(self, active: bool):
        if hasattr(self, "preview_box"):
            self.preview_box.set_sensitive(active)
        if not active:
            self._preview_elapsed = 0.0
            self._preview_total = 0.0
            self._preview_base_start = 0.0
            self._preview_label = ""
            self._preview_is_full_media = False
            if hasattr(self, "img_play_pause"):
                self.img_play_pause.set_from_icon_name(
                    "media-playback-start-symbolic", Gtk.IconSize.BUTTON
                )
            if hasattr(self, "lbl_preview_title"):
                self.lbl_preview_title.set_text("")
            if hasattr(self, "preview_scale"):
                self.preview_scale.set_range(0.0, 100.0)
                self.preview_scale.set_value(0.0)
            if hasattr(self, "lbl_preview_time"):
                self.lbl_preview_time.set_text("00:00 / 00:00 [00:00:00]")

    def stop_preview(self):
        self._terminate_proc_group(self.preview_proc)
        self.preview_proc = None
        if self._preview_is_full_media and self.current_media:
            self._preview_elapsed = 0.0
            self._preview_paused = True
            self.img_play_pause.set_from_icon_name(
                "media-playback-start-symbolic", Gtk.IconSize.BUTTON
            )
            self._update_preview_ui()
            return
        _model, treeiter = self.tracks_tree.get_selection().get_selected()
        if treeiter:
            self._load_track_to_preview(treeiter)
        else:
            self._preview_paused = False
            self._set_preview_active(False)

    def _poll_preview_proc(self):
        if self._preview_paused:
            return False
        if self.preview_proc is None:
            self._set_preview_active(False)
            return False

        ret = self.preview_proc.poll()
        if ret is None and self._preview_elapsed + 0.25 >= self._preview_total:
            self._terminate_proc_group(self.preview_proc)
            self.preview_proc = None
            ret = 0

        if ret is not None:
            proc = self.preview_proc
            self.preview_proc = None
            if ret > 0:
                self.stop_preview()
                err_text = proc.stderr.read().strip() if proc and proc.stderr else ""
                self.show_dialog(
                    Gtk.MessageType.ERROR,
                    _("Preview Error"),
                    err_text or f"ffplay exited with code {ret}",
                )
                return False

            if self._preview_is_full_media:
                self.stop_preview()
            elif getattr(self, "_edit_mode", False):
                self._preview_paused = True
                self._preview_elapsed = self._preview_total
                self.img_play_pause.set_from_icon_name(
                    "media-playback-start-symbolic", Gtk.IconSize.BUTTON
                )
                self._update_preview_ui()
            else:
                if not self._advance_to_next_track_and_play():
                    self.stop_preview()
            return False

        self._preview_elapsed = min(self._preview_total, self._preview_elapsed + 0.25)
        self._update_preview_ui()
        return True

    def _advance_to_next_track_and_play(self) -> bool:
        """Select and start playing the next track in the tracklist."""
        selection = self.tracks_tree.get_selection()
        model, treeiter = selection.get_selected()
        if not treeiter:
            return False

        next_iter = model.iter_next(treeiter)
        if not next_iter:
            return False

        next_path = model.get_path(next_iter)
        selection.select_path(next_path)
        self.tracks_tree.set_cursor(next_path, None, False)
        self.tracks_tree.scroll_to_cell(next_path, None, False, 0.0, 0.0)
        try:
            self._spawn_ffplay_at(0.0)
            GLib.timeout_add(250, self._poll_preview_proc)
            return True
        except OSError as e:
            self.show_dialog(Gtk.MessageType.ERROR, _("Preview Error"), str(e))
            return False
