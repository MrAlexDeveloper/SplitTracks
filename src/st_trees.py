# st_trees.py

import os
import threading
import gi

gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import GdkPixbuf, GLib, Gtk

from st_core import (
    SUPPORTED_MEDIA_EXTS,
    get_media_thumbnail_path,
    is_video_media,
    parse_filename_tags,
    parse_tracks_file,
)
from st_formats import get_media_info_summary
from st_i18n import _


class TreesMixin:
    """Управление таблицами медиафайлов и треков: загрузка, миниатюры и чекбоксы."""

    def _on_files_tree_query_tooltip(self, widget, x, y, _keyboard_mode, tooltip):
        bin_x, bin_y = widget.convert_widget_to_bin_window_coords(x, y)
        hit = widget.get_path_at_pos(bin_x, bin_y)
        if hit is None:
            return False
        path, _col, _cx, _cy = hit
        widget.set_tooltip_row(tooltip, path)
        tooltip.set_text(self.files_store[path][3])
        return True

    def _on_tracks_tree_query_tooltip(self, widget, x, y, _keyboard_mode, tooltip):
        bin_x, bin_y = widget.convert_widget_to_bin_window_coords(x, y)
        hit = widget.get_path_at_pos(bin_x, bin_y)
        if hit is None:
            return False
        path, _col, _cx, _cy = hit
        row = self.tracks_store[path]
        track_full = (
            f"{row[0]}. {row[3]} - {row[4]}" if row[3] else f"{row[0]}. {row[4]}"
        )
        widget.set_tooltip_row(tooltip, path)
        tooltip.set_text(track_full)
        return True

    def _on_track_selected(self, selection):
        if self.preview_proc and self.preview_proc.poll() is None:
            self._terminate_proc_group(self.preview_proc)
            self.preview_proc = None

        _model, treeiter = selection.get_selected()
        if treeiter:
            self._load_track_to_preview(treeiter)
        else:
            self._set_preview_active(False)
        self._sync_editor_from_selected_track()

    def _on_file_check_toggled(self, cell, path_str):
        row = self.files_store[path_str]
        if not row[1]:
            return
        row[0] = not row[0]
        self._sync_header_checkbox_and_extract_btn()

    def _on_header_check_clicked(self, column):
        ready_rows = [r for r in self.files_store if r[1]]
        if not ready_rows:
            self.header_check.set_active(False)
            return
        all_checked = all(r[0] for r in ready_rows)
        new_state = not all_checked
        for r in ready_rows:
            r[0] = new_state
        self._sync_header_checkbox_and_extract_btn()

    def _get_checked_ready_rows(self):
        return [r for r in self.files_store if r[1] and r[0]]

    def _toggle_selected_file_check(self):
        """Toggle batch selection checkbox on the currently highlighted media file."""
        selection = self.files_tree.get_selection()
        model, treeiter = selection.get_selected()
        if not treeiter:
            return
        row = model[treeiter]
        if row[1]:  # Only ready files with a .tracks file can be checked
            row[0] = not row[0]
            self._sync_header_checkbox_and_extract_btn()

        next_iter = model.iter_next(treeiter)
        if next_iter:
            next_path = model.get_path(next_iter)
            selection.select_path(next_path)
            self.files_tree.set_cursor(next_path, None, False)
            self.files_tree.scroll_to_cell(next_path, None, False, 0.0, 0.0)

    def _sync_header_checkbox_and_extract_btn(self):
        ready_rows = [r for r in self.files_store if r[1]]
        checked_rows = [r for r in ready_rows if r[0]]

        if not ready_rows or len(checked_rows) == 0:
            self.header_check.set_inconsistent(False)
            self.header_check.set_active(False)
        elif len(checked_rows) == len(ready_rows):
            self.header_check.set_inconsistent(False)
            self.header_check.set_active(True)
        else:
            self.header_check.set_inconsistent(True)

        if checked_rows:
            self.btn_extract.set_label(
                _("_Split Selected [{count}]").format(count=len(checked_rows))
            )
            self.btn_extract.set_sensitive(True)
        else:
            self.btn_extract.set_label(_("_Split Tracks"))
            self.btn_extract.set_sensitive(len(self.parsed_tracks) > 0)

        self._sync_menu_sensitivity()

    def _make_default_media_pixbuf(self, filename):
        _vw, _vh, audio_px = self.config.get_thumb_dimensions()
        icon_name = "video-x-generic" if is_video_media(filename) else "audio-x-generic"
        theme = Gtk.IconTheme.get_default()
        try:
            return theme.load_icon(icon_name, audio_px, Gtk.IconLookupFlags.FORCE_SIZE)
        except Exception:
            return None

    def _load_thumbnails_async(self, generation, items):
        vid_w, vid_h, _audio_px = self.config.get_thumb_dimensions()

        def worker():
            for row_idx, media_path in items:
                if self._dir_generation != generation:
                    return
                thumb_path = get_media_thumbnail_path(media_path)
                if not thumb_path:
                    continue
                try:
                    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                        thumb_path, vid_w, vid_h, True
                    )
                except Exception:
                    continue

                def apply_pb(r_idx=row_idx, m_path=media_path, pixbuf=pb):
                    if self._dir_generation != generation:
                        return False
                    if 0 <= r_idx < len(self.files_store):
                        if self.files_store[r_idx][4] == m_path:
                            self.files_store[r_idx][6] = pixbuf
                    return False

                GLib.idle_add(apply_pb)

        threading.Thread(target=worker, daemon=True).start()

    def _update_source_media_info_async(self, media_path: str):
        """Асинхронно запрашивает параметры медиафайла через ffprobe и обновляет статусную строку."""
        self._set_source_status_text(_("Analyzing media..."))

        def worker():
            summary = get_media_info_summary(media_path)

            def apply_text():
                if self.current_media == media_path:
                    self._set_source_status_text(summary or _("No media selected"))
                return False

            GLib.idle_add(apply_text)

        threading.Thread(target=worker, daemon=True).start()

    def load_directory(self, folder, preserve_selection=False):
        if not folder or not os.path.isdir(folder):
            return

        self._dir_generation += 1
        cur_gen = self._dir_generation

        prev_checked = (
            {r[4] for r in self.files_store if r[0] and r[1]}
            if preserve_selection
            else set()
        )
        prev_media = self.current_media if preserve_selection else None
        self.current_media = None
        self.current_tracks_file = None

        self.entry_work_dir.set_text(folder)
        self.files_store.clear()
        self.tracks_store.clear()
        self.parsed_tracks.clear()
        self.btn_extract.set_sensitive(False)
        self._set_source_status_text(_("No media selected"))
        self._saved_media_index = 0
        self._saved_track_index = 0

        entries = sorted(
            f
            for f in os.listdir(folder)
            if os.path.isfile(os.path.join(folder, f))
            and os.path.splitext(f)[1].lower() in SUPPORTED_MEDIA_EXTS
        )

        media_items = []
        target_idx = 0 if len(entries) > 0 else None
        for idx, fname in enumerate(entries):
            media_path = os.path.join(folder, fname)
            stem = os.path.splitext(fname)[0]
            tracks_path = os.path.join(folder, f"{stem}.tracks")
            has_tracks = os.path.isfile(tracks_path)
            status = "OK" if has_tracks else "--"
            is_checked = has_tracks and (media_path in prev_checked)
            default_pb = self._make_default_media_pixbuf(fname)
            self.files_store.append(
                [
                    is_checked,
                    has_tracks,
                    status,
                    fname,
                    media_path,
                    tracks_path if has_tracks else "",
                    default_pb,
                ]
            )
            media_items.append((idx, media_path))
            if prev_media and media_path == prev_media:
                target_idx = idx

        self._sync_header_checkbox_and_extract_btn()
        self._sync_menu_sensitivity()

        if media_items:
            self._load_thumbnails_async(cur_gen, media_items)

        if target_idx is not None:
            self._saved_media_index = target_idx
            target_path = Gtk.TreePath.new_from_indices([target_idx])
            self.files_tree.grab_focus()
            self.files_tree.get_selection().select_path(target_path)
            self.files_tree.scroll_to_cell(target_path, None, False, 0.0, 0.0)
            self.files_tree.set_cursor(target_path, None, False)

    def on_file_selected(self, selection):
        model, treeiter = selection.get_selected()
        if not treeiter:
            self._set_source_status_text(_("No media selected"))
            self._sync_menu_sensitivity()
            return

        new_idx = model.get_path(treeiter).get_indices()[0]
        _, _, _, _, media_path, tracks_path, _ = model[treeiter]

        is_same_media = media_path == self.current_media
        self._saved_media_index = new_idx

        if is_same_media:
            self._sync_menu_sensitivity()
            return

        self._saved_track_index = 0
        self.current_media = media_path
        self.current_tracks_file = tracks_path if tracks_path else None
        self._update_source_media_info_async(media_path)

        stem = os.path.splitext(os.path.basename(media_path))[0]
        artist, album = parse_filename_tags(stem)

        self.tracks_store.clear()
        self.parsed_tracks.clear()

        if self.current_tracks_file and os.path.isfile(self.current_tracks_file):
            self.parsed_tracks, artist, album = parse_tracks_file(
                self.current_tracks_file, artist, album
            )
            self._loaded_default_artist = artist
            self.entry_artist.set_text(artist)
            self.entry_album.set_text(album)
            self._clear_all_entry_selections()

            for idx, (st, en, tr_art, tr_tit) in enumerate(self.parsed_tracks, start=1):
                self.tracks_store.append([f"{idx:02d}", st, en, tr_art, tr_tit])
            if len(self.tracks_store) > 0:
                first_track = Gtk.TreePath.new_from_indices([0])
                self.tracks_tree.get_selection().select_path(first_track)
                self.tracks_tree.scroll_to_cell(first_track, None, False, 0.0, 0.0)
        else:
            self._loaded_default_artist = artist
            self.entry_artist.set_text(artist)
            self.entry_album.set_text(album)
            self._clear_all_entry_selections()

        self._sync_header_checkbox_and_extract_btn()
        self._sync_editor_from_selected_track()
        self._sync_menu_sensitivity()
