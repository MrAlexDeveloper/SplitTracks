# st_hotkeys.py

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk

from st_dialogs import translate_keyval_to_latin
from st_guide import show_user_guide_dialog


class HotkeysMixin:
    """Global keyboard shortcuts for the SplitTracks main window."""

    def _on_window_key_press(self, widget, event):
        if self.is_processing:
            return True

        ctrl = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        alt = bool(event.state & Gdk.ModifierType.MOD1_MASK)
        shift = bool(event.state & Gdk.ModifierType.SHIFT_MASK)
        key = translate_keyval_to_latin(event)
        focused = self.get_focus()
        in_entry = isinstance(focused, Gtk.Entry)

        if event.keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            backwards = shift or (event.keyval == Gdk.KEY_ISO_Left_Tab)
            self._cycle_focus_within_group(backwards=backwards)
            return True

        if ctrl and not alt and key in (ord("q"), ord("w")):
            self._on_exit_clicked(None)
            return True

        if ctrl and alt and key == ord("s"):
            self._open_settings_menu_from_shortcut()
            return True

        if event.keyval == Gdk.KEY_F5 or (ctrl and not alt and key == ord("r")):
            self.load_directory(self.config.work_dir, preserve_selection=True)
            return True

        if ctrl and not alt and key == ord("o"):
            self.on_select_work_dir(None)
            return True

        if event.keyval == Gdk.KEY_F1:
            show_user_guide_dialog(self)
            return True

        if event.keyval == Gdk.KEY_F2 and not (ctrl or alt):
            if self.btn_edit_track.get_sensitive():
                self.btn_edit_track.set_active(not self.btn_edit_track.get_active())
            return True

        # Open top-level menus (File / Tracks / Help) regardless of active layout
        if alt and not ctrl and not shift:
            if event.keyval in (Gdk.KEY_f, Gdk.KEY_F) and hasattr(self, "mi_file_root"):
                self.menubar.select_item(self.mi_file_root)
                return True
            if event.keyval in (Gdk.KEY_t, Gdk.KEY_T) and hasattr(
                self, "mi_tracks_root"
            ):
                self.menubar.select_item(self.mi_tracks_root)
                return True
            if event.keyval in (
                Gdk.KEY_h,
                Gdk.KEY_H,
                Gdk.KEY_c,
                Gdk.KEY_C,
                Gdk.KEY_Cyrillic_es,
                Gdk.KEY_Cyrillic_ES,
            ) and hasattr(self, "mi_help_root"):
                self.menubar.select_item(self.mi_help_root)
                return True

        if event.keyval == Gdk.KEY_Escape:
            return self._handle_escape_key(focused)

        if event.keyval in (Gdk.KEY_space, Gdk.KEY_KP_Space) and not (ctrl or alt):
            return self._handle_space_key(focused, in_entry)

        if not in_entry and not (ctrl or alt):
            # Mute toggle (M / Cyrillic soft sign on physical M key)
            if key == ord("m"):
                self._toggle_preview_mute()
                return True

            # Volume Up (+ / = / KP_Add / physical '=' keycode 21 in any layout)
            if (
                event.keyval in (Gdk.KEY_plus, Gdk.KEY_KP_Add, Gdk.KEY_equal)
                or key == ord("=")
                or event.hardware_keycode == 21
            ):
                self._adjust_preview_volume(5)
                return True

            # Volume Down (- / _ / KP_Subtract / physical '-' keycode 20 in any layout)
            if (
                event.keyval in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract, Gdk.KEY_underscore)
                or key == ord("-")
                or event.hardware_keycode == 20
            ):
                self._adjust_preview_volume(-5)
                return True

            if self._edit_mode:
                if key == ord("["):
                    self._apply_player_pos_to_start()
                    return True
                if key == ord("]"):
                    self._apply_player_pos_to_end()
                    return True

        return self._handle_seek_keys(event, in_entry, ctrl, alt)

    def _handle_escape_key(self, focused):
        if focused is self.entry_work_dir:
            self.entry_work_dir.set_text(self.config.work_dir or "")
            self._focus_files_tree()
            return True
        if self._is_in_id3_group(focused) is not None:
            if self._last_active_list == "tracks" and len(self.tracks_store) > 0:
                self._focus_tracks_tree()
            else:
                self._focus_files_tree()
            return True
        if (self.preview_proc and self.preview_proc.poll() is None) or (
            self._preview_paused and self._preview_elapsed > 0
        ):
            self.stop_preview()
            if len(self.tracks_store) > 0:
                self._focus_tracks_tree()
            return True
        if (
            focused is self.files_tree
            and len(self.tracks_store) > 0
            and self.preview_box.get_sensitive()
        ):
            self._focus_tracks_tree()
            return True
        return False

    def _handle_space_key(self, focused, in_entry):
        if focused in (self.entry_track_start, self.entry_track_end):
            if focused is self.entry_track_start:
                self._commit_start_entry(self.entry_track_start, refocus=False)
            else:
                self._commit_end_entry(self.entry_track_end, refocus=False)
            if self.preview_box.get_sensitive():
                self._on_play_pause_clicked(None)
            return True

        if in_entry:
            return False

        # In the left media file list, Space toggles batch selection instead of launching playback
        if focused is self.files_tree or (
            isinstance(focused, Gtk.Widget) and focused.is_ancestor(self.files_tree)
        ):
            self._toggle_selected_file_check()
            return True

        if self.preview_box.get_sensitive():
            self._on_play_pause_clicked(None)
            return True
        return False

    def _handle_seek_keys(self, event, in_entry, ctrl, alt):
        if not (
            self.preview_box.get_sensitive() and self._preview_total > 0 and not alt
        ):
            return False

        if not in_entry and not ctrl:
            if event.keyval in (Gdk.KEY_Left, Gdk.KEY_KP_Left):
                self._seek_preview_to(self._preview_elapsed - 5.0)
                return True
            if event.keyval in (Gdk.KEY_Right, Gdk.KEY_KP_Right):
                self._seek_preview_to(self._preview_elapsed + 5.0)
                return True

        if ctrl:
            if event.keyval in (Gdk.KEY_Home, Gdk.KEY_KP_Home):
                self._seek_preview_to(0.0)
                return True
            if event.keyval in (Gdk.KEY_End, Gdk.KEY_KP_End):
                self._seek_preview_to(max(0.0, self._preview_total - 5.0))
                return True

        return False

    def _on_tree_volume_and_edit_key_press(self, _widget, event):
        if self.is_processing:
            return True
        ctrl = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        alt = bool(event.state & Gdk.ModifierType.MOD1_MASK)
        if ctrl or alt:
            return False

        key = translate_keyval_to_latin(event)
        if key == ord("m"):
            self._toggle_preview_mute()
            return True

        if (
            event.keyval in (Gdk.KEY_plus, Gdk.KEY_KP_Add, Gdk.KEY_equal)
            or key == ord("=")
            or event.hardware_keycode == 21
        ):
            self._adjust_preview_volume(5)
            return True

        if (
            event.keyval in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract, Gdk.KEY_underscore)
            or key == ord("-")
            or event.hardware_keycode == 20
        ):
            self._adjust_preview_volume(-5)
            return True

        if self._edit_mode:
            if key == ord("["):
                self._apply_player_pos_to_start()
                return True
            if key == ord("]"):
                self._apply_player_pos_to_end()
                return True

        return False
