#!/usr/bin/env python3

# splittracks.py

import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from st_deps import check_core_gi_deps, prompt_install_ffmpeg
from st_settings import apply_gtk_theme

check_core_gi_deps()

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from st_i18n import APP_VERSION, _, apply_gtk_text_direction

apply_gtk_text_direction(Gtk)

from st_actions import ActionsMixin
from st_batch import BatchExtractMixin
from st_config import ConfigManager
from st_context import ContextMenuMixin
from st_dialogs import build_modern_dialog
from st_editor import TrackEditorMixin
from st_focus import FocusMixin
from st_hotkeys import HotkeysMixin
from st_menubar import MenuBarMixin
from st_panes import PanesBuilderMixin
from st_player import PlayerMixin
from st_trees import TreesMixin

APP_CSS = b"""
tooltip, tooltip.background {
    background-color: @theme_base_color;
    color: @theme_fg_color;
    border: 1px solid @borders;
    border-radius: 6px;
    padding: 5px 9px;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.2);
}
tooltip label {
    color: @theme_fg_color;
    font-weight: normal;
    text-shadow: none;
}
treeview.dim-inactive:not(:focus):selected,
treeview.dim-inactive:not(:focus) cell:selected {
    background-color: alpha(@theme_selected_bg_color, 0.14);
    color: @theme_fg_color;
    border-top: 1px solid alpha(@theme_selected_bg_color, 0.85);
    border-bottom: 1px solid alpha(@theme_selected_bg_color, 0.85);
}
scale.player-seek trough {
    min-height: 8px;
    border-radius: 4px;
    background-color: alpha(@theme_fg_color, 0.22);
    border: 1px solid alpha(@theme_fg_color, 0.35);
}
scale.player-seek highlight {
    min-height: 8px;
    border-radius: 4px;
    background-color: #3daee9;
    border: 1px solid #2980b9;
}
scale.player-seek slider {
    min-width: 16px;
    min-height: 16px;
    margin: -5px 0;
    border-radius: 50%;
    background-color: @theme_base_color;
    border: 2px solid #3daee9;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.45);
}
scale.player-seek slider:hover {
    background-color: #3daee9;
    border-color: @theme_fg_color;
}
"""


class SplitTracksWindow(
    Gtk.Window,
    MenuBarMixin,
    PanesBuilderMixin,
    TreesMixin,
    ContextMenuMixin,
    ActionsMixin,
    BatchExtractMixin,
    FocusMixin,
    HotkeysMixin,
    PlayerMixin,
    TrackEditorMixin,
):
    def __init__(self):
        super().__init__(title=f"SplitTracks v{APP_VERSION}")

        self.config = ConfigManager()
        apply_gtk_theme(self.config.dark_theme)
        self.set_default_size(self.config.width, self.config.height)
        if self.config.x is not None and self.config.y is not None:
            self.set_position(Gtk.WindowPosition.NONE)
            self.move(int(self.config.x), int(self.config.y))
        else:
            self.set_position(Gtk.WindowPosition.CENTER)

        self.set_border_width(0)
        self.set_icon_name("audio-x-generic")

        self.current_media = None
        self.current_tracks_file = None
        self.parsed_tracks = []
        self.is_processing = False

        self._saved_media_index = 0
        self._saved_track_index = 0
        self._last_active_list = "files"
        self._dir_generation = 0

        self._init_menubar_state()
        self._init_player_state()
        self._init_editor_state()
        self._apply_css()

        self.connect("configure-event", self._on_configure_event)
        self.connect("delete-event", self._on_delete_event)
        self.connect("key-press-event", self._on_window_key_press)
        self.connect("focus-in-event", lambda _w, _e: self._refresh_system_volume_ui())

        self._build_ui()
        self._set_preview_active(False)
        self._sync_menu_sensitivity()

        if self.config.work_dir and os.path.isdir(self.config.work_dir):
            self.load_directory(self.config.work_dir)

        GLib.idle_add(self._focus_files_tree)
        GLib.idle_add(self._check_runtime_deps)

    def _check_runtime_deps(self):
        prompt_install_ffmpeg(self, build_modern_dialog, _)
        return False

    def _apply_css(self):
        provider = Gtk.CssProvider()
        provider.load_from_data(APP_CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    def _restart_for_language_change(self):
        self.stop_all_playback()
        if hasattr(self, "paned"):
            pos = self.paned.get_position()
            if pos >= 120:
                self.config.paned_pos = pos
        self.config.save()
        os.execv(sys.executable, [sys.executable] + sys.argv)

    def _on_configure_event(self, widget, event):
        if self.get_visible():
            x, y = self.get_position()
            w, h = self.get_size()
            self.config.x = x
            self.config.y = y
            self.config.width = w
            self.config.height = h
        return False

    def _on_paned_position_changed(self, paned, param):
        if self.get_visible():
            pos = paned.get_position()
            if pos >= 120:
                self.config.paned_pos = pos

    def _on_delete_event(self, widget, event):
        if self.is_processing:
            return True
        self.stop_all_playback()
        if hasattr(self, "paned"):
            pos = self.paned.get_position()
            if pos >= 120:
                self.config.paned_pos = pos
        self.config.save()
        return False

    def _on_exit_clicked(self, button):
        if not self._on_delete_event(self, None):
            self.destroy()

    def _build_ui(self):
        outer_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(outer_vbox)

        outer_vbox.pack_start(self._build_menubar(), False, False, 0)

        main_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        main_vbox.set_border_width(10)
        outer_vbox.pack_start(main_vbox, True, True, 0)

        top_bar_hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        main_vbox.pack_start(top_bar_hbox, False, False, 0)

        btn_open = Gtk.Button.new_with_mnemonic(_("Select F_older"))
        btn_open.set_image(
            Gtk.Image.new_from_icon_name("folder-open-symbolic", Gtk.IconSize.BUTTON)
        )
        btn_open.set_always_show_image(True)
        btn_open.connect("clicked", self.on_select_work_dir)
        top_bar_hbox.pack_start(btn_open, False, False, 0)

        self.entry_work_dir = Gtk.Entry()
        self.entry_work_dir.set_placeholder_text(_("No working folder selected"))
        self.entry_work_dir.connect("activate", self._on_work_dir_entry_activate)
        top_bar_hbox.pack_start(self.entry_work_dir, True, True, 0)

        self.paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.paned.set_position(self.config.paned_pos)
        self.paned.connect("notify::position", self._on_paned_position_changed)
        main_vbox.pack_start(self.paned, True, True, 0)

        self.paned.pack1(self._build_left_pane(), False, False)
        self.paned.pack2(self._build_right_pane(), True, True)

        bottom_hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        main_vbox.pack_end(bottom_hbox, False, False, 0)

        bottom_hbox.pack_start(self._build_player_bar(), True, True, 0)

        self.btn_extract = Gtk.Button.new_with_mnemonic(_("_Split Tracks"))
        self.btn_extract.get_style_context().add_class("suggested-action")
        self.btn_extract.set_valign(Gtk.Align.CENTER)
        self.btn_extract.set_sensitive(False)
        self.btn_extract.connect("clicked", self.on_extract_clicked)
        bottom_hbox.pack_end(self.btn_extract, False, False, 0)


class SplitTracksApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.custom.splittracks")
        self.window = None

    def do_activate(self):
        if not self.window:
            self.window = SplitTracksWindow()
            self.window.set_application(self)
        self.window.show_all()
        self.window.present()


if __name__ == "__main__":
    app = SplitTracksApp()
    app.run(sys.argv)
