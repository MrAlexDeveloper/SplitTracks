import os
import shlex
import signal
import subprocess
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk

from st_core import format_hhmmss, to_seconds
from st_deps import get_missing_ffmpeg_tools, prompt_install_ffmpeg
from st_dialogs import build_modern_dialog
from st_i18n import _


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
        self._auto_next = True

    def _build_player_bar(self) -> Gtk.Box:
        self.preview_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)

        # Кнопка Play / Pause
        self.btn_play_pause = Gtk.Button()
        self.btn_play_pause.set_can_focus(False)
        self.img_play_pause = Gtk.Image.new_from_icon_name(
            "media-playback-start-symbolic", Gtk.IconSize.BUTTON
        )
        self.btn_play_pause.set_image(self.img_play_pause)
        self.btn_play_pause.set_tooltip_text(_("Play / Pause (Space)"))
        self.btn_play_pause.connect("clicked", self._on_play_pause_clicked)
        self.preview_box.pack_start(self.btn_play_pause, False, False, 0)

        # Кнопка Stop
        self.btn_stop_preview = Gtk.Button()
        self.btn_stop_preview.set_can_focus(False)
        self.btn_stop_preview.set_image(
            Gtk.Image.new_from_icon_name(
                "media-playback-stop-symbolic", Gtk.IconSize.BUTTON
            )
        )
        self.btn_stop_preview.set_tooltip_text(_("Stop (Esc)"))
        self.btn_stop_preview.connect("clicked", lambda _btn: self.stop_preview())
        self.preview_box.pack_start(self.btn_stop_preview, False, False, 0)

        # Кнопка режима: непрерывное воспроизведение / остановка в конце трека
        self.btn_auto_next = Gtk.ToggleButton()
        self.btn_auto_next.set_can_focus(False)
        self.btn_auto_next.set_active(True)
        self.btn_auto_next.set_image(
            Gtk.Image.new_from_icon_name(
                "media-playlist-consecutive-symbolic", Gtk.IconSize.BUTTON
            )
        )
        self.btn_auto_next.set_tooltip_text(
            _(
                "Continuous playback (on) / Pause at track end to check transition (off) (Alt+M)"
            )
        )
        self.btn_auto_next.connect(
            "toggled",
            lambda btn: setattr(self, "_auto_next", btn.get_active()),
        )
        self.preview_box.pack_start(self.btn_auto_next, False, False, 0)

        # Название играющего трека
        self.lbl_preview_title = Gtk.Label(xalign=0)
        self.lbl_preview_title.set_ellipsize(3)
        self.lbl_preview_title.set_max_width_chars(24)
        self.preview_box.pack_start(self.lbl_preview_title, False, False, 0)

        # Слайдер перемотки и прогресса
        self.preview_scale = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, 0, 100, 1
        )
        self.preview_scale.set_can_focus(False)
        self.preview_scale.set_increments(5, 15)
        self.preview_scale.set_draw_value(False)
        self.preview_scale.set_hexpand(True)
        self.preview_scale.set_tooltip_text(
            _("Seek: drag slider, Left/Right (±5s), Ctrl+Home / Ctrl+End")
        )
        self.preview_scale.connect("button-press-event", self._on_scale_press)
        self.preview_scale.connect("button-release-event", self._on_scale_release)
        self.preview_scale.connect("value-changed", self._on_scale_value_changed)
        self.preview_box.pack_start(self.preview_scale, True, True, 0)

        # Тайминг справа: "00:15 / 03:10 [01:14:20]"
        self.lbl_preview_time = Gtk.Label(label="00:00 / 00:00 [00:00:00]")
        self.preview_box.pack_start(self.lbl_preview_time, False, False, 0)

        return self.preview_box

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
        """Подбирает команду системного плеера для запуска через Popen."""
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

    def _play_media_file(self, media_path):
        if not media_path or not os.path.isfile(media_path):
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
        """Запускает ffplay с заданной позиции внутри текущего трека с учётом Fade In / Fade Out."""
        self._terminate_proc_group(self.preview_proc)
        self.preview_proc = None

        rem = max(0.5, self._preview_total - offset_in_track)
        abs_start = self._preview_base_start + offset_in_track

        fade_in = int(self.spin_fade_in.get_value()) if hasattr(self, "spin_fade_in") else 0
        fade_out = int(self.spin_fade_out.get_value()) if hasattr(self, "spin_fade_out") else 0

        af_filters = []
        # Если Fade In ещё не закончился к моменту offset_in_track
        if fade_in > 0 and offset_in_track < fade_in:
            rem_fade_in = min(rem, fade_in - offset_in_track)
            af_filters.append(f"afade=t=in:st=0:d={rem_fade_in:.2f}")

        # Если есть Fade Out — вычисляем, через сколько секунд от текущей позиции он начнётся
        if fade_out > 0 and self._preview_total > fade_out:
            fade_out_start_in_track = self._preview_total - fade_out
            rel_fo_start = max(0.0, fade_out_start_in_track - offset_in_track)
            actual_fo_dur = min(rem - rel_fo_start, float(fade_out))
            if actual_fo_dur > 0.05:
                af_filters.append(f"afade=t=out:st={rel_fo_start:.2f}:d={actual_fo_dur:.2f}")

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
            # asetpts=PTS-STARTPTS сбрасывает таймкоды потока после -ss в 0.00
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

            # Если бегунок дошёл до конца трека:
            if self._preview_elapsed >= self._preview_total - 0.5:
                if not self._auto_next:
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

        if len(self.tracks_store) > 0:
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
        if len(self.tracks_store) > 0:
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
        """Загружает данные выделенного трека в плеер без автоматического запуска."""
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

        self.lbl_preview_title.set_text(self._preview_label)
        self.lbl_preview_title.set_tooltip_text(self._preview_label)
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
            if hasattr(self, "img_play_pause"):
                self.img_play_pause.set_from_icon_name(
                    "media-playback-start-symbolic", Gtk.IconSize.BUTTON
                )
            if hasattr(self, "lbl_preview_title"):
                self.lbl_preview_title.set_text("")
                self.lbl_preview_title.set_tooltip_text("")
            if hasattr(self, "preview_scale"):
                self.preview_scale.set_range(0.0, 100.0)
                self.preview_scale.set_value(0.0)
            if hasattr(self, "lbl_preview_time"):
                self.lbl_preview_time.set_text("00:00 / 00:00 [00:00:00]")

    def stop_preview(self):
        self._terminate_proc_group(self.preview_proc)
        self.preview_proc = None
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

            # Нормальное завершение трека (ret == 0):
            if not self._auto_next:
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
        """Переключает выделение на следующий трек в таблице и запускает его."""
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
        # select_path вызовет _on_track_selected -> _load_track_to_preview,
        # после чего запускаем воспроизведение:
        try:
            self._spawn_ffplay_at(0.0)
            GLib.timeout_add(250, self._poll_preview_proc)
            return True
        except OSError as e:
            self.show_dialog(Gtk.MessageType.ERROR, _("Preview Error"), str(e))
            return False
