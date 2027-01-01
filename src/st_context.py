# st_context.py

import os
import subprocess
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk

from st_i18n import _


class ContextMenuMixin:
    """Контекстные меню правой кнопки мыши для списков медиафайлов и треков."""

    def _on_files_tree_button_press(self, treeview, event):
        if event.type == Gdk.EventType.BUTTON_PRESS and event.button == 3:
            hit = treeview.get_path_at_pos(int(event.x), int(event.y))
            if hit is not None:
                path, col, _cx, _cy = hit
                treeview.grab_focus()
                treeview.get_selection().select_path(path)
                treeview.set_cursor(path, col, False)
                media_path = self.files_store[path][4]
                self._show_file_context_menu(event, media_path)
                return True
        return False

    def _on_files_tree_popup_menu(self, treeview):
        selection = treeview.get_selection()
        model, treeiter = selection.get_selected()
        if not treeiter:
            return False

        path = model.get_path(treeiter)
        media_path = model[treeiter][4]
        self._show_file_context_menu(None, media_path, treeview=treeview, path=path)
        return True

    def _show_file_context_menu(self, event, media_path, treeview=None, path=None):
        menu = Gtk.Menu()

        item_play = Gtk.MenuItem(label=_("Play"))
        item_play.connect("activate", lambda _w: self._play_media_file(media_path))
        menu.append(item_play)

        menu.append(Gtk.SeparatorMenuItem())

        item_open_loc = Gtk.MenuItem(label=_("Open File Location"))
        item_open_loc.connect(
            "activate", lambda _w: self._open_file_location(media_path)
        )
        menu.append(item_open_loc)

        menu.show_all()
        if event is not None:
            menu.popup_at_pointer(event)
        elif treeview is not None and path is not None:
            bin_win = treeview.get_bin_window()
            rect = treeview.get_cell_area(path, treeview.get_column(2))
            menu.popup_at_rect(
                bin_win,
                rect,
                Gdk.Gravity.SOUTH_WEST,
                Gdk.Gravity.NORTH_WEST,
                None,
            )

    def _open_file_location(self, media_path):
        if not media_path or not os.path.exists(media_path):
            return
        folder = os.path.dirname(media_path)
        uri = Gio.File.new_for_path(media_path).get_uri()

        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            bus.call_sync(
                "org.freedesktop.FileManager1",
                "/org/freedesktop/FileManager1",
                "org.freedesktop.FileManager1",
                "ShowItems",
                GLib.Variant("(ass)", ([uri], "")),
                None,
                Gio.DBusCallFlags.NONE,
                1500,
                None,
            )
            return
        except Exception:
            pass

        try:
            subprocess.Popen(
                ["xdg-open", folder],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError as e:
            self.show_dialog(Gtk.MessageType.ERROR, _("Error"), str(e))

    def _on_tracks_tree_button_press(self, treeview, event):
        if event.type == Gdk.EventType.BUTTON_PRESS and event.button == 3:
            hit = treeview.get_path_at_pos(int(event.x), int(event.y))
            if hit is not None:
                path, col, _cx, _cy = hit
                treeview.grab_focus()
                treeview.get_selection().select_path(path)
                treeview.set_cursor(path, col, False)
                self._show_track_context_menu(event, path, treeview=treeview)
                return True
        return False

    def _on_tracks_tree_popup_menu(self, treeview):
        selection = treeview.get_selection()
        model, treeiter = selection.get_selected()
        if not treeiter:
            return False

        path = model.get_path(treeiter)
        self._show_track_context_menu(None, path, treeview=treeview)
        return True

    def _show_track_context_menu(self, event, path, treeview=None):
        menu = Gtk.Menu()

        item_play = Gtk.MenuItem(label=_("Play"))
        item_play.connect(
            "activate", lambda _w: self.on_track_preview(self.tracks_tree, path, None)
        )
        menu.append(item_play)

        menu.append(Gtk.SeparatorMenuItem())

        item_open_loc = Gtk.MenuItem(label=_("Open File Location"))
        has_tracks_file = bool(
            self.current_tracks_file and os.path.exists(self.current_tracks_file)
        )
        item_open_loc.set_sensitive(has_tracks_file)
        item_open_loc.connect(
            "activate", lambda _w: self._open_file_location(self.current_tracks_file)
        )
        menu.append(item_open_loc)

        menu.show_all()
        if event is not None:
            menu.popup_at_pointer(event)
        elif treeview is not None and path is not None:
            bin_win = treeview.get_bin_window()
            col = treeview.get_column(4) or treeview.get_column(0)
            rect = treeview.get_cell_area(path, col)
            menu.popup_at_rect(
                bin_win,
                rect,
                Gdk.Gravity.SOUTH_WEST,
                Gdk.Gravity.NORTH_WEST,
                None,
            )
