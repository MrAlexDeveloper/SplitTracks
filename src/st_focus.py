# st_focus.py

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk


class FocusMixin:
    """Навигация фокуса между таблицей файлов, треклистом и полями ID3."""

    def _clear_all_entry_selections(self):
        for w in (
            self.entry_artist,
            self.entry_album,
            self.spin_fade_in,
            self.spin_fade_out,
            self.entry_track_start,
            self.entry_track_end,
        ):
            pos = w.get_position()
            w.select_region(pos, pos)

    def _on_files_tree_focus_in(self, widget, event):
        self._last_active_list = "files"
        return False

    def _on_tracks_tree_focus_in(self, widget, event):
        self._last_active_list = "tracks"
        return False

    def _focus_files_tree(self):
        self._last_active_list = "files"
        self._clear_all_entry_selections()

        t_sel = self.tracks_tree.get_selection()
        t_model, t_iter = t_sel.get_selected()
        if t_iter:
            self._saved_track_index = t_model.get_path(t_iter).get_indices()[0]
        else:
            cursor_path, _ = self.tracks_tree.get_cursor()
            if cursor_path:
                self._saved_track_index = cursor_path.get_indices()[0]

        self.files_tree.grab_focus()
        f_sel = self.files_tree.get_selection()
        f_model, f_iter = f_sel.get_selected()
        total_files = len(self.files_store)

        if f_iter:
            idx = f_model.get_path(f_iter).get_indices()[0]
        elif 0 <= self._saved_media_index < total_files:
            idx = self._saved_media_index
        elif total_files > 0:
            idx = 0
        else:
            return False

        target = Gtk.TreePath.new_from_indices([idx])
        f_sel.select_path(target)
        self.files_tree.set_cursor(target, None, False)
        self.files_tree.scroll_to_cell(target, None, False, 0.0, 0.0)
        return False

    def _focus_tracks_tree(self):
        total_tracks = len(self.tracks_store)
        if total_tracks == 0:
            return self._focus_files_tree()

        self._last_active_list = "tracks"
        self._clear_all_entry_selections()

        f_sel = self.files_tree.get_selection()
        f_model, f_iter = f_sel.get_selected()
        if f_iter:
            self._saved_media_index = f_model.get_path(f_iter).get_indices()[0]
        else:
            cursor_path, _ = self.files_tree.get_cursor()
            if cursor_path:
                self._saved_media_index = cursor_path.get_indices()[0]

        self.tracks_tree.grab_focus()
        t_sel = self.tracks_tree.get_selection()
        t_model, t_iter = t_sel.get_selected()

        if t_iter:
            idx = t_model.get_path(t_iter).get_indices()[0]
        elif 0 <= self._saved_track_index < total_tracks:
            idx = self._saved_track_index
        else:
            idx = 0

        target = Gtk.TreePath.new_from_indices([idx])
        t_sel.select_path(target)
        self.tracks_tree.set_cursor(target, None, False)
        self.tracks_tree.scroll_to_cell(target, None, False, 0.0, 0.0)
        return False

    def _focus_id3_field(self, widget):
        focused = self.get_focus()
        if focused is self.tracks_tree or (
            isinstance(focused, Gtk.Widget) and focused.is_ancestor(self.tracks_tree)
        ):
            self._last_active_list = "tracks"
        elif focused is self.files_tree or (
            isinstance(focused, Gtk.Widget) and focused.is_ancestor(self.files_tree)
        ):
            self._last_active_list = "files"

        self._clear_all_entry_selections()
        widget.grab_focus()
        widget.select_region(0, -1)

    def _is_in_id3_group(self, focused):
        id3_widgets = [
            self.entry_artist,
            self.entry_album,
            self.spin_fade_in,
            self.spin_fade_out,
        ]
        for w in id3_widgets:
            if focused is w or (
                isinstance(focused, Gtk.Widget) and focused.is_ancestor(w)
            ):
                return w
        return None

    def _cycle_focus_within_group(self, backwards=False):
        focused = self.get_focus()
        id3_widgets = [
            self.entry_artist,
            self.entry_album,
            self.spin_fade_in,
            self.spin_fade_out,
        ]
        active_id3 = self._is_in_id3_group(focused)

        if active_id3 is not None:
            idx = id3_widgets.index(active_id3)
            step = -1 if backwards else 1
            next_w = id3_widgets[(idx + step) % len(id3_widgets)]
            self._focus_id3_field(next_w)
            return

        if focused is self.entry_track_start:
            self.entry_track_end.grab_focus()
            self.entry_track_end.select_region(0, -1)
            return

        if focused is self.entry_track_end:
            self._focus_tracks_tree()
            return

        if focused is self.files_tree or (
            isinstance(focused, Gtk.Widget) and focused.is_ancestor(self.files_tree)
        ):
            if len(self.tracks_store) > 0:
                self._focus_tracks_tree()
        else:
            self._focus_files_tree()

    def _on_id3_widget_key_press(self, widget, event):
        if event.keyval in (Gdk.KEY_Up, Gdk.KEY_Down, Gdk.KEY_KP_Up, Gdk.KEY_KP_Down):
            return True

        if isinstance(widget, Gtk.SpinButton):
            if event.keyval in (Gdk.KEY_plus, Gdk.KEY_KP_Add, Gdk.KEY_equal):
                widget.spin(Gtk.SpinType.STEP_FORWARD, 1)
                return True
            if event.keyval in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
                widget.spin(Gtk.SpinType.STEP_BACKWARD, 1)
                return True

        return False

    def _on_entry_focus_out(self, entry, event):
        pos = entry.get_position()
        entry.select_region(pos, pos)
        return False
