import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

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
        self._updating_editor_widgets = False
        self._ed_start_sec = 0
        self._ed_end_sec = 0
        self._cached_media_for_dur = None
        self._cached_media_max_sec = None

    def _make_time_control(self, tooltip_entry: str, on_step_cb, on_commit_cb):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)

        entry = Gtk.Entry()
        entry.set_width_chars(8)
        entry.set_max_length(8)
        entry.set_alignment(0.5)
        entry.set_tooltip_text(tooltip_entry)
        entry.connect("activate", lambda w: on_commit_cb(w))
        entry.connect("focus-out-event", lambda w, _e: on_commit_cb(w) or False)
        box.pack_start(entry, False, False, 0)

        btn_minus = Gtk.Button(label="−")
        btn_minus.set_can_focus(False)
        btn_minus.set_tooltip_text("-1s")
        btn_minus.connect("clicked", lambda _b: on_step_cb(-1))
        box.pack_start(btn_minus, False, False, 0)

        btn_plus = Gtk.Button(label="+")
        btn_plus.set_can_focus(False)
        btn_plus.set_tooltip_text("+1s")
        btn_plus.connect("clicked", lambda _b: on_step_cb(1))
        box.pack_start(btn_plus, False, False, 0)

        return box, entry

    def _build_editor_bar(self) -> Gtk.Box:
        edit_bar_hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        self.btn_edit_track = Gtk.ToggleButton.new_with_mnemonic(_("_Edit"))
        self.btn_edit_track.set_tooltip_text(_("Toggle track timing editor (F2)"))
        self.btn_edit_track.set_sensitive(False)
        self.btn_edit_track.connect("toggled", self._on_edit_mode_toggled)
        edit_bar_hbox.pack_start(self.btn_edit_track, False, False, 0)

        self.editor_controls_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.editor_controls_box.set_sensitive(False)
        edit_bar_hbox.pack_start(self.editor_controls_box, True, True, 0)

        lbl_start_ed = Gtk.Label(label=_("Start:"))
        self.editor_controls_box.pack_start(lbl_start_ed, False, False, 0)

        start_box, self.entry_track_start = self._make_time_control(
            _("Track start time (HH:MM:SS, +/- 1s)"),
            lambda delta: self._set_track_start_sec(self._ed_start_sec + delta),
            self._commit_start_entry,
        )
        self.editor_controls_box.pack_start(start_box, False, False, 0)

        self.btn_grab_start = Gtk.Button()
        self.btn_grab_start.set_can_focus(False)
        self.btn_grab_start.set_image(
            Gtk.Image.new_from_icon_name("go-down-symbolic", Gtk.IconSize.BUTTON)
        )
        self.btn_grab_start.set_tooltip_text(_("Set Start from current player position ([)"))
        self.btn_grab_start.connect("clicked", lambda _b: self._apply_player_pos_to_start())
        self.editor_controls_box.pack_start(self.btn_grab_start, False, False, 0)

        lbl_end_ed = Gtk.Label(label=_("End:"))
        lbl_end_ed.set_margin_start(6)
        self.editor_controls_box.pack_start(lbl_end_ed, False, False, 0)

        end_box, self.entry_track_end = self._make_time_control(
            _("Track end time (HH:MM:SS, +/- 1s)"),
            lambda delta: self._set_track_end_sec(self._ed_end_sec + delta),
            self._commit_end_entry,
        )
        self.editor_controls_box.pack_start(end_box, False, False, 0)

        self.btn_grab_end = Gtk.Button()
        self.btn_grab_end.set_can_focus(False)
        self.btn_grab_end.set_image(
            Gtk.Image.new_from_icon_name("go-down-symbolic", Gtk.IconSize.BUTTON)
        )
        self.btn_grab_end.set_tooltip_text(_("Set End from current player position (])"))
        self.btn_grab_end.connect("clicked", lambda _b: self._apply_player_pos_to_end())
        self.editor_controls_box.pack_start(self.btn_grab_end, False, False, 0)

        return edit_bar_hbox

    def _commit_start_entry(self, entry):
        txt = entry.get_text().strip()
        try:
            sec = to_seconds(txt) if ":" in txt else int(float(txt))
            self._set_track_start_sec(max(0, sec))
        except Exception:
            entry.set_text(format_hhmmss(self._ed_start_sec))

    def _commit_end_entry(self, entry):
        txt = entry.get_text().strip()
        try:
            sec = to_seconds(txt) if ":" in txt else int(float(txt))
            self._set_track_end_sec(max(0, sec))
        except Exception:
            entry.set_text(format_hhmmss(self._ed_end_sec))

    def _on_edit_mode_toggled(self, toggle_btn):
        self._edit_mode = toggle_btn.get_active()
        has_sel = self.tracks_tree.get_selection().get_selected()[1] is not None
        self.editor_controls_box.set_sensitive(self._edit_mode and has_sel)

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
        if not self._edit_mode:
            return
        model, treeiter = self.tracks_tree.get_selection().get_selected()
        if not treeiter:
            return

        idx = model.get_path(treeiter).get_indices()[0]
        cur_end = to_seconds(model[idx][2])

        # Нижняя граница: не меньше 0 и не раньше конца предыдущего трека
        min_start = to_seconds(model[idx - 1][2]) if idx > 0 else 0
        # Верхняя граница: минимум 1 секунда до конца текущего трека
        max_start = max(min_start, cur_end - 1)

        clamped_start = max(min_start, min(max_start, int(new_start)))

        self._ed_start_sec = clamped_start
        model[idx][1] = format_hhmmss(clamped_start)
        self.entry_track_start.set_text(format_hhmmss(clamped_start))
        self._commit_tracks_edit(idx)

    def _set_track_end_sec(self, new_end: int):
        if not self._edit_mode:
            return
        model, treeiter = self.tracks_tree.get_selection().get_selected()
        if not treeiter:
            return

        idx = model.get_path(treeiter).get_indices()[0]
        cur_start = to_seconds(model[idx][1])

        # Нижняя граница: минимум на 1 секунду больше начала текущего трека
        min_end = cur_start + 1
        # Верхняя граница: не позже начала следующего трека или реальной длины файла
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
        if not self._edit_mode or not self.preview_box.get_sensitive():
            return
        abs_sec = int(round(self._preview_base_start + self._preview_elapsed))
        self._set_track_start_sec(abs_sec)

    def _apply_player_pos_to_end(self):
        if not self._edit_mode or not self.preview_box.get_sensitive():
            return
        abs_sec = int(round(self._preview_base_start + self._preview_elapsed))
        self._set_track_end_sec(abs_sec)

    def _get_current_media_max_sec(self) -> int:
        if not self.current_media:
            return 86400
        if self._cached_media_for_dur != self.current_media:
            self._cached_media_for_dur = self.current_media
            self._cached_media_max_sec = get_media_duration(self.current_media)
        return self._cached_media_max_sec if self._cached_media_max_sec is not None else 86400
