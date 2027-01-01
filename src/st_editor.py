# st_editor.py

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from st_core import (
    backup_tracks_file_once,
    format_hhmmss,
    get_media_duration,
    save_tracks_file,
    to_seconds,
)
from st_i18n import _


class TrackEditorMixin:
    """Миксин редактирования границ (Start/End) выбранного трека с автосохранением и .bak."""

    def _init_editor_state(self):
        self._backed_up_tracks_files = set()
        self._edit_mode = False
        self._ed_start_sec = 0
        self._ed_end_sec = 0
        self._cached_media_for_dur = None
        self._cached_media_max_sec = None

    def _make_time_control(self, on_step_cb, on_commit_cb, on_cancel_cb):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)

        entry = Gtk.Entry()
        entry.set_width_chars(8)
        entry.set_max_length(8)
        entry.set_alignment(0.5)

        def handle_step(delta):
            if entry.has_focus():
                on_commit_cb(entry, refocus=False)
            on_step_cb(delta)

        def on_focus_out(w, _e):
            on_commit_cb(w, refocus=False)
            pos = w.get_position()
            w.select_region(pos, pos)
            return False

        def on_key_press(w, e):
            if e.keyval == Gdk.KEY_Escape:
                on_cancel_cb(w)
                return True
            if e.keyval in (Gdk.KEY_plus, Gdk.KEY_KP_Add, Gdk.KEY_equal):
                handle_step(1)
                return True
            if e.keyval in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
                handle_step(-1)
                return True
            return False

        entry.connect("activate", lambda w: on_commit_cb(w, refocus=True))
        entry.connect("focus-out-event", on_focus_out)
        entry.connect("key-press-event", on_key_press)
        box.pack_start(entry, False, False, 0)

        btn_minus = Gtk.Button(label="−")
        btn_minus.set_can_focus(False)
        btn_minus.connect("clicked", lambda _b: handle_step(-1))
        box.pack_start(btn_minus, False, False, 0)

        btn_plus = Gtk.Button(label="+")
        btn_plus.set_can_focus(False)
        btn_plus.connect("clicked", lambda _b: handle_step(1))
        box.pack_start(btn_plus, False, False, 0)

        return box, entry

    @staticmethod
    def _make_grab_button(hotkey_char: str, on_click_cb) -> Gtk.Button:
        btn = Gtk.Button()
        btn.set_can_focus(False)
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        icon = Gtk.Image.new_from_icon_name("go-down-symbolic", Gtk.IconSize.BUTTON)
        lbl = Gtk.Label()
        lbl.set_markup(
            f"<small><tt>{GLib.markup_escape_text(hotkey_char)}</tt></small>"
        )
        lbl.get_style_context().add_class("dim-label")
        box.pack_start(icon, False, False, 0)
        box.pack_start(lbl, False, False, 0)
        btn.add(box)
        btn.connect("clicked", lambda _b: on_click_cb())
        return btn

    def _build_editor_bar(self) -> Gtk.Box:
        edit_bar_hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        self.btn_edit_track = Gtk.ToggleButton.new_with_mnemonic(_("_Edit"))
        self.btn_edit_track.set_active(False)
        self.btn_edit_track.set_sensitive(False)
        self.btn_edit_track.connect("toggled", self._on_edit_mode_toggled)
        edit_bar_hbox.pack_start(self.btn_edit_track, False, False, 0)

        self.editor_controls_box = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL, spacing=6
        )
        self.editor_controls_box.set_sensitive(False)
        edit_bar_hbox.pack_start(self.editor_controls_box, True, True, 0)

        lbl_start_ed = Gtk.Label(label=_("Start:"))
        self.editor_controls_box.pack_start(lbl_start_ed, False, False, 0)

        start_box, self.entry_track_start = self._make_time_control(
            lambda delta: self._set_track_start_sec(self._ed_start_sec + delta),
            self._commit_start_entry,
            self._cancel_start_entry,
        )
        self.editor_controls_box.pack_start(start_box, False, False, 0)

        self.btn_grab_start = self._make_grab_button(
            "[", self._apply_player_pos_to_start
        )
        self.editor_controls_box.pack_start(self.btn_grab_start, False, False, 0)

        lbl_end_ed = Gtk.Label(label=_("End:"))
        lbl_end_ed.set_margin_start(6)
        self.editor_controls_box.pack_start(lbl_end_ed, False, False, 0)

        end_box, self.entry_track_end = self._make_time_control(
            lambda delta: self._set_track_end_sec(self._ed_end_sec + delta),
            self._commit_end_entry,
            self._cancel_end_entry,
        )
        self.editor_controls_box.pack_start(end_box, False, False, 0)

        self.btn_grab_end = self._make_grab_button("]", self._apply_player_pos_to_end)
        self.editor_controls_box.pack_start(self.btn_grab_end, False, False, 0)

        return edit_bar_hbox

    def _on_edit_mode_toggled(self, toggle_btn):
        self._edit_mode = toggle_btn.get_active()
        has_sel = self.tracks_tree.get_selection().get_selected()[
            1
        ] is not None and bool(self.current_tracks_file)
        self.editor_controls_box.set_sensitive(self._edit_mode and has_sel)

    def _cancel_start_entry(self, entry):
        entry.set_text(format_hhmmss(self._ed_start_sec))
        self.tracks_tree.grab_focus()

    def _cancel_end_entry(self, entry):
        entry.set_text(format_hhmmss(self._ed_end_sec))
        self.tracks_tree.grab_focus()

    def _commit_start_entry(self, entry, refocus=False):
        txt = entry.get_text().strip()
        old_start = self._ed_start_sec
        try:
            sec = to_seconds(txt) if ":" in txt else int(float(txt))
            self._set_track_start_sec(max(0, sec))
        except Exception:
            entry.set_text(format_hhmmss(self._ed_start_sec))
        if refocus:
            self.tracks_tree.grab_focus()
            if self._ed_start_sec != old_start and self.preview_box.get_sensitive():
                self._preview_elapsed = 0.0
                self._update_preview_ui()
                try:
                    was_paused = self._preview_paused
                    self._spawn_ffplay_at(0.0)
                    if was_paused:
                        GLib.timeout_add(250, self._poll_preview_proc)
                except OSError as e:
                    self.show_dialog(Gtk.MessageType.ERROR, _("Preview Error"), str(e))

    def _commit_end_entry(self, entry, refocus=False):
        txt = entry.get_text().strip()
        old_end = self._ed_end_sec
        try:
            sec = to_seconds(txt) if ":" in txt else int(float(txt))
            self._set_track_end_sec(max(0, sec))
        except Exception:
            entry.set_text(format_hhmmss(self._ed_end_sec))
        if refocus:
            self.tracks_tree.grab_focus()
            if self._ed_end_sec != old_end and self.preview_box.get_sensitive():
                fade_out = (
                    int(self.spin_fade_out.get_value())
                    if hasattr(self, "spin_fade_out")
                    else 0
                )
                rewind_sec = float(fade_out) + 2.0 if fade_out > 0 else 5.0
                new_pos = max(0.0, self._preview_total - rewind_sec)
                self._preview_elapsed = new_pos
                self._update_preview_ui()
                try:
                    was_paused = self._preview_paused
                    self._spawn_ffplay_at(new_pos)
                    if was_paused:
                        GLib.timeout_add(250, self._poll_preview_proc)
                except OSError as e:
                    self.show_dialog(Gtk.MessageType.ERROR, _("Preview Error"), str(e))

    def _sync_editor_from_selected_track(self):
        model, treeiter = self.tracks_tree.get_selection().get_selected()
        has_sel = treeiter is not None and bool(self.current_tracks_file)
        self.btn_edit_track.set_sensitive(has_sel)
        self.editor_controls_box.set_sensitive(self._edit_mode and has_sel)

        if not has_sel:
            self._ed_start_sec = 0
            self._ed_end_sec = 0
            self.entry_track_start.set_text("00:00:00")
            self.entry_track_end.set_text("00:00:00")
            return

        idx = model.get_path(treeiter).get_indices()[0]
        start_s = to_seconds(model[idx][1])
        end_s = to_seconds(model[idx][2])

        self._ed_start_sec = start_s
        self._ed_end_sec = end_s
        self.entry_track_start.set_text(format_hhmmss(start_s))
        self.entry_track_end.set_text(format_hhmmss(end_s))

    def _commit_tracks_edit(self, changed_idx: int):
        """Обновляет self.parsed_tracks, делает .bak (1 раз за сессию) и сохраняет .tracks."""
        self.parsed_tracks = [
            (row[1], row[2], row[3], row[4]) for row in self.tracks_store
        ]
        if self.current_tracks_file:
            backup_tracks_file_once(
                self.current_tracks_file, self._backed_up_tracks_files, max_backups=5
            )
            save_tracks_file(
                self.current_tracks_file,
                self.current_media,
                self.entry_artist.get_text(),
                self.parsed_tracks,
                album=self.entry_album.get_text(),
            )

        if 0 <= changed_idx < len(self.tracks_store):
            st = to_seconds(self.tracks_store[changed_idx][1])
            en = to_seconds(self.tracks_store[changed_idx][2])
            self._preview_base_start = float(st)
            self._preview_total = float(max(1, en - st))
            self._preview_elapsed = min(self._preview_elapsed, self._preview_total)
            self.preview_scale.set_range(0.0, self._preview_total)
            self._update_preview_ui()

    def _set_track_start_sec(self, new_start: int):
        if not self._edit_mode or not self.editor_controls_box.get_sensitive():
            return
        model, treeiter = self.tracks_tree.get_selection().get_selected()
        if not treeiter:
            return

        idx = model.get_path(treeiter).get_indices()[0]
        cur_end = to_seconds(model[idx][2])

        min_start = to_seconds(model[idx - 1][2]) if idx > 0 else 0
        max_start = max(min_start, cur_end - 1)
        clamped_start = max(min_start, min(max_start, int(new_start)))

        self._ed_start_sec = clamped_start
        model[idx][1] = format_hhmmss(clamped_start)
        self.entry_track_start.set_text(format_hhmmss(clamped_start))
        self._commit_tracks_edit(idx)

    def _set_track_end_sec(self, new_end: int):
        if not self._edit_mode or not self.editor_controls_box.get_sensitive():
            return
        model, treeiter = self.tracks_tree.get_selection().get_selected()
        if not treeiter:
            return

        idx = model.get_path(treeiter).get_indices()[0]
        cur_start = to_seconds(model[idx][1])

        min_end = cur_start + 1
        if idx + 1 < len(model):
            next_start = to_seconds(model[idx + 1][1])
            max_end = max(min_end, next_start)
        else:
            media_max = self._get_current_media_max_sec()
            max_end = max(min_end, media_max)

        clamped_end = max(min_end, min(max_end, int(new_end)))

        self._ed_end_sec = clamped_end
        model[idx][2] = format_hhmmss(clamped_end)
        self.entry_track_end.set_text(format_hhmmss(clamped_end))
        self._commit_tracks_edit(idx)

    def _apply_player_pos_to_start(self):
        if (
            not self._edit_mode
            or not self.editor_controls_box.get_sensitive()
            or not self.preview_box.get_sensitive()
        ):
            return
        abs_sec = int(round(self._preview_base_start + self._preview_elapsed))
        self._set_track_start_sec(abs_sec)

    def _apply_player_pos_to_end(self):
        if (
            not self._edit_mode
            or not self.editor_controls_box.get_sensitive()
            or not self.preview_box.get_sensitive()
        ):
            return
        abs_sec = int(round(self._preview_base_start + self._preview_elapsed))
        self._set_track_end_sec(abs_sec)

    def _get_current_media_max_sec(self) -> int:
        if not self.current_media:
            return 86400
        if self._cached_media_for_dur != self.current_media:
            self._cached_media_for_dur = self.current_media
            self._cached_media_max_sec = get_media_duration(self.current_media)
        return (
            self._cached_media_max_sec
            if self._cached_media_max_sec is not None
            else 86400
        )
