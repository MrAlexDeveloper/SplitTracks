#!/usr/bin/env python3
import os
import shlex
import signal
import subprocess
import sys
import threading

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from st_deps import check_core_gi_deps, get_missing_ffmpeg_tools, prompt_install_ffmpeg

check_core_gi_deps()

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk

from st_i18n import APP_BUILD_DATE, APP_VERSION, _, apply_gtk_text_direction

apply_gtk_text_direction(Gtk)

from st_config import ConfigManager
from st_core import (
    SUPPORTED_MEDIA_EXTS,
    extract_single_track,
    generate_tracks_from_text,
    get_media_thumbnail_path,
    is_video_media,
    parse_filename_tags,
    parse_tracks_file,
    sanitize_filename,
)
from st_i18n import APP_BUILD_DATE, APP_VERSION, _
from st_settings import SettingsMenuButton

from st_core import (
    SUPPORTED_MEDIA_EXTS,
    extract_single_track,
    generate_tracks_from_text,
    get_media_thumbnail_path,
    is_video_media,
    parse_filename_tags,
    parse_tracks_file,
    sanitize_filename,
    to_seconds,
)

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
"""


def _translate_keyval_to_latin(event):
    """Map hardware keycode to lowercase Latin keyval regardless of active keyboard layout."""
    lower = Gdk.keyval_to_lower(event.keyval)
    if 0x20 <= lower <= 0x7E:
        return lower
    display = Gdk.Display.get_default()
    if display:
        keymap = Gdk.Keymap.get_for_display(display)
        ok, keyval, _, _, _ = keymap.translate_keyboard_state(
            event.hardware_keycode, Gdk.ModifierType(0), 0
        )
        if ok:
            return Gdk.keyval_to_lower(keyval)
    return lower


def _build_modern_dialog(
    parent,
    win_title,
    primary_text,
    secondary_text=None,
    icon_name="dialog-information",
    buttons=None,
    default_response=Gtk.ResponseType.OK,
):
    """Create a clean native XFCE/GTK3 dialog with right-aligned compact buttons."""
    dialog = Gtk.Dialog(title=win_title, transient_for=parent, modal=True)
    dialog.set_resizable(False)
    dialog.set_position(
        Gtk.WindowPosition.CENTER_ON_PARENT if parent else Gtk.WindowPosition.CENTER
    )
    dialog.set_icon_name(icon_name)

    content = dialog.get_content_area()
    content.set_border_width(18)
    content.set_spacing(14)

    hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
    hbox.set_valign(Gtk.Align.CENTER)

    icon_img = Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.DIALOG)
    icon_img.set_pixel_size(48)
    icon_img.set_valign(Gtk.Align.START)
    hbox.pack_start(icon_img, False, False, 0)

    text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    text_box.set_valign(Gtk.Align.CENTER)

    primary_lbl = Gtk.Label(xalign=0)
    primary_lbl.set_line_wrap(True)
    primary_lbl.set_max_width_chars(48)
    primary_lbl.set_markup(f"<b><big>{GLib.markup_escape_text(primary_text)}</big></b>")
    text_box.pack_start(primary_lbl, False, False, 0)

    if secondary_text:
        secondary_lbl = Gtk.Label(xalign=0)
        secondary_lbl.set_line_wrap(True)
        secondary_lbl.set_max_width_chars(52)
        secondary_lbl.set_text(secondary_text)
        text_box.pack_start(secondary_lbl, False, False, 0)

    hbox.pack_start(text_box, True, True, 0)
    content.pack_start(hbox, True, True, 0)

    action_area = dialog.get_action_area()
    action_area.set_border_width(8)
    action_area.set_spacing(8)
    action_area.set_layout(Gtk.ButtonBoxStyle.END)

    if buttons is None:
        buttons = [(_("OK"), Gtk.ResponseType.OK, "suggested-action")]

    for btn_label, resp_id, style_class in buttons:
        btn = dialog.add_button(btn_label, resp_id)
        btn.set_use_underline(True)
        btn.set_size_request(96, -1)
        if style_class:
            btn.get_style_context().add_class(style_class)

    if default_response is not None:
        dialog.set_default_response(default_response)

    dialog.show_all()
    return dialog


class ProgressDialog(Gtk.Dialog):
    def __init__(self, parent, config, total_tracks):
        super().__init__(
            title=_("Splitting Tracks"),
            transient_for=parent,
            modal=True,
        )
        self.config = config
        self.set_default_size(self.config.progress_width, self.config.progress_height)
        self.set_size_request(440, 150)
        self.set_resizable(True)
        self.set_deletable(False)
        self.set_icon_name("audio-x-generic")
        self.cancelled = False

        box = self.get_content_area()
        box.set_border_width(18)
        box.set_spacing(12)

        self.lbl_status = Gtk.Label(label=_("Preparing..."), xalign=0)
        self.lbl_status.set_ellipsize(3)
        self.lbl_status.set_hexpand(True)
        box.pack_start(self.lbl_status, False, False, 0)

        self.progress = Gtk.ProgressBar(show_text=True)
        self.progress.set_text(f"0 / {total_tracks}")
        self.progress.set_hexpand(True)
        box.pack_start(self.progress, False, False, 0)

        action_area = self.get_action_area()
        action_area.set_border_width(8)
        action_area.set_spacing(8)
        action_area.set_layout(Gtk.ButtonBoxStyle.END)

        self.btn_cancel = self.add_button(_("_Cancel"), Gtk.ResponseType.CANCEL)
        self.btn_cancel.set_use_underline(True)
        self.btn_cancel.set_size_request(100, -1)
        self.btn_cancel.connect("clicked", self._on_cancel_clicked)

        self.connect("configure-event", self._on_configure_event)
        self.connect("key-press-event", self._on_key_press)
        self.show_all()

    def _on_key_press(self, widget, event):
        alt = bool(event.state & Gdk.ModifierType.MOD1_MASK)
        key = _translate_keyval_to_latin(event)
        if (alt and key == ord("c")) or event.keyval == Gdk.KEY_Escape:
            if self.btn_cancel.get_sensitive():
                self._on_cancel_clicked(self.btn_cancel)
            return True
        return False

    def _on_configure_event(self, widget, event):
        if self.get_visible():
            w, h = self.get_size()
            if w >= 440 and h >= 150:
                self.config.progress_width = w
                self.config.progress_height = h
        return False

    def save_and_destroy(self):
        if self.get_visible():
            w, h = self.get_size()
            if w >= 440 and h >= 150:
                self.config.progress_width = w
                self.config.progress_height = h
        self.config.save()
        self.destroy()

    def _on_cancel_clicked(self, button):
        self.cancelled = True
        self.btn_cancel.set_sensitive(False)
        self.lbl_status.set_text(_("Cancelling after current track..."))

    def update_state(self, current_idx, total, title, batch_prefix=""):
        self.progress.set_fraction((current_idx - 1) / max(1, total))
        self.progress.set_text(f"{current_idx} / {total}")
        prefix = f"{batch_prefix} " if batch_prefix else ""
        self.lbl_status.set_text(f"{prefix}[{current_idx}/{total}] {title}")


class SplitTracksWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title=f"SplitTracks v{APP_VERSION}")

        self.config = ConfigManager()
        self.set_default_size(self.config.width, self.config.height)
        if self.config.x is not None and self.config.y is not None:
            self.set_position(Gtk.WindowPosition.NONE)
            self.move(int(self.config.x), int(self.config.y))
        else:
            self.set_position(Gtk.WindowPosition.CENTER)

        self.set_border_width(10)
        self.set_icon_name("audio-x-generic")

        self.current_media = None
        self.current_tracks_file = None
        self.parsed_tracks = []
        self.is_processing = False
        self.preview_proc = None
        self.external_player_proc = None

        self._saved_media_index = 0
        self._saved_track_index = 0
        self._last_active_list = "files"
        self._dir_generation = 0
        self._preview_elapsed = 0.0
        self._preview_label = ""

        self._apply_css()

        self.connect("configure-event", self._on_configure_event)
        self.connect("delete-event", self._on_delete_event)
        self.connect("key-press-event", self._on_window_key_press)

        self._build_ui()

        if self.config.work_dir and os.path.isdir(self.config.work_dir):
            self.load_directory(self.config.work_dir)

        GLib.idle_add(self._focus_files_tree)
        GLib.idle_add(self._check_runtime_deps)

    def _check_runtime_deps(self):
        prompt_install_ffmpeg(self, _build_modern_dialog, _)
        return False

    def _apply_css(self):
        provider = Gtk.CssProvider()
        provider.load_from_data(APP_CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    def _clear_all_entry_selections(self):
        for w in (
            self.entry_artist,
            self.entry_album,
            self.spin_fade_in,
            self.spin_fade_out,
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

    def _on_window_key_press(self, widget, event):
        if self.is_processing:
            return True

        ctrl = bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        alt = bool(event.state & Gdk.ModifierType.MOD1_MASK)
        shift = bool(event.state & Gdk.ModifierType.SHIFT_MASK)
        key = _translate_keyval_to_latin(event)

        if event.keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            backwards = shift or (event.keyval == Gdk.KEY_ISO_Left_Tab)
            self._cycle_focus_within_group(backwards=backwards)
            return True

        if ctrl and not alt and key in (ord("q"), ord("w")):
            self._on_exit_clicked(None)
            return True

        if event.keyval == Gdk.KEY_F5 or ((ctrl or alt) and key == ord("r")):
            self.load_directory(self.config.work_dir, preserve_selection=True)
            return True

        if (ctrl or alt) and key == ord("o"):
            self.on_select_work_dir(None)
            return True

        if alt and not ctrl and key == ord("p"):
            self.btn_settings.clicked()
            return True

        if alt and not ctrl and key == ord("a"):
            self.on_about_clicked(None)
            return True

        if alt and not ctrl and key == ord("n"):
            if self.btn_paste.get_sensitive():
                self.on_create_tracks_from_clipboard(None)
            return True

        if alt and not ctrl and key == ord("c"):
            if self.btn_clear_tracks.get_sensitive():
                self.on_clear_tracks_clicked(None)
            return True

        if alt and not ctrl and key == ord("s"):
            if self.btn_extract.get_sensitive():
                self.on_extract_clicked(None)
            return True

        if alt and not ctrl and key == ord("t"):
            self._focus_id3_field(self.entry_artist)
            return True

        if alt and not ctrl and key == ord("l"):
            self._focus_id3_field(self.entry_album)
            return True

        if alt and not ctrl and key == ord("i"):
            self._focus_id3_field(self.spin_fade_in)
            return True

        if alt and not ctrl and key == ord("u"):
            self._focus_id3_field(self.spin_fade_out)
            return True

        if event.keyval == Gdk.KEY_Escape:
            focused = self.get_focus()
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
            if self.preview_proc and self.preview_proc.poll() is None:
                self.stop_preview()
                return True

        return False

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
        main_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.add(main_vbox)

        # --- TOP BAR (Thunar-style location bar + stacked right controls) ---
        header_hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        main_vbox.pack_start(header_hbox, False, False, 0)

        # Левая/центральная часть: 2 строки
        left_header_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        header_hbox.pack_start(left_header_vbox, True, True, 0)

        # Строка 1: [Select Working Folder] [Refresh] [ Поле пути на всю ширину ]
        path_hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        left_header_vbox.pack_start(path_hbox, False, False, 0)

        btn_open = Gtk.Button.new_with_mnemonic(_("Select F_older"))
        btn_open.set_image(
            Gtk.Image.new_from_icon_name("folder-open-symbolic", Gtk.IconSize.BUTTON)
        )
        btn_open.set_always_show_image(True)
        btn_open.set_tooltip_text(_("Select working folder (Alt+O / Ctrl+O)"))
        btn_open.connect("clicked", self.on_select_work_dir)
        path_hbox.pack_start(btn_open, False, False, 0)

        btn_refresh = Gtk.Button()
        btn_refresh.set_image(
            Gtk.Image.new_from_icon_name("view-refresh-symbolic", Gtk.IconSize.BUTTON)
        )
        btn_refresh.set_tooltip_text(_("Refresh file list (F5 / Alt+R / Ctrl+R)"))
        btn_refresh.connect(
            "clicked",
            lambda btn: self.load_directory(
                self.config.work_dir, preserve_selection=True
            ),
        )
        path_hbox.pack_start(btn_refresh, False, False, 0)

        self.entry_work_dir = Gtk.Entry()
        self.entry_work_dir.set_placeholder_text(_("No working folder selected"))
        self.entry_work_dir.set_tooltip_text(
            _("Working folder path (press Enter to open)")
        )
        self.entry_work_dir.connect("activate", self._on_work_dir_entry_activate)
        path_hbox.pack_start(self.entry_work_dir, True, True, 0)

        # Строка 2: справа кнопка Settings (напротив правой колонки)
        sub_bar_hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        left_header_vbox.pack_start(sub_bar_hbox, False, False, 0)

        self.btn_settings = SettingsMenuButton(
            config=self.config,
            on_thumb_size_changed_cb=self._on_thumb_size_changed,
            on_restart_requested_cb=self._restart_for_language_change,
        )
        sub_bar_hbox.pack_end(self.btn_settings, False, False, 0)

        # Правая колонка управления: Exit сверху, About строго под Exit
        right_ctrl_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        header_hbox.pack_end(right_ctrl_vbox, False, False, 0)

        btn_exit = Gtk.Button(label=_("Exit"))
        btn_exit.set_tooltip_text(_("Exit application (Ctrl+Q / Ctrl+W)"))
        btn_exit.connect("clicked", self._on_exit_clicked)
        right_ctrl_vbox.pack_start(btn_exit, False, False, 0)

        btn_about = Gtk.Button.new_with_mnemonic(_("_About"))
        btn_about.set_tooltip_text(_("About SplitTracks (Alt+A)"))
        btn_about.connect("clicked", self.on_about_clicked)
        right_ctrl_vbox.pack_start(btn_about, False, False, 0)

        # --- MAIN PANED AREA ---
        self.paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.paned.set_position(self.config.paned_pos)
        self.paned.connect("notify::position", self._on_paned_position_changed)
        main_vbox.pack_start(self.paned, True, True, 0)

        # LEFT PANE: Media and .tracks status
        left_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        left_vbox.set_margin_end(6)
        self.paned.pack1(left_vbox, False, False)

        lbl_files = Gtk.Label(xalign=0)
        lbl_files.set_markup(
            f"<b>{GLib.markup_escape_text(_('Files in Directory:'))}</b>"
        )
        left_vbox.pack_start(lbl_files, False, False, 0)

        # [ checked, activatable, status, fname, media_path, tracks_path, pixbuf ]
        self.files_store = Gtk.ListStore(
            bool, bool, str, str, str, str, GdkPixbuf.Pixbuf
        )
        self.files_tree = Gtk.TreeView(model=self.files_store)
        self.files_tree.set_enable_search(False)
        self.files_tree.set_activate_on_single_click(False)
        self.files_tree.get_style_context().add_class("dim-inactive")
        self.files_tree.set_tooltip_text(
            _(
                "Double-click or press Enter to play track via ffplay (Tab to switch lists)"
            )
        )
        self.files_tree.connect("row-activated", self.on_media_preview)
        self.files_tree.connect("focus-in-event", self._on_files_tree_focus_in)
        self.files_tree.connect("button-press-event", self._on_files_tree_button_press)

        # Колонка 0: чекбокс группового выбора (активен только для записей со статусом OK)
        toggle_renderer = Gtk.CellRendererToggle()
        toggle_renderer.connect("toggled", self._on_file_check_toggled)
        col_check = Gtk.TreeViewColumn(
            "", toggle_renderer, active=0, activatable=1, visible=1
        )
        col_check.set_resizable(False)
        col_check.set_clickable(True)
        self.header_check = Gtk.CheckButton()
        self.header_check.set_tooltip_text(_("Select / deselect all ready tracks"))
        self.header_check.show()
        col_check.set_widget(self.header_check)
        col_check.connect("clicked", self._on_header_check_clicked)
        self.files_tree.append_column(col_check)

        col_tracks = Gtk.TreeViewColumn(_("Tracks"), Gtk.CellRendererText(), text=2)
        col_tracks.set_resizable(False)
        self.files_tree.append_column(col_tracks)

        col_media = Gtk.TreeViewColumn(_("Media"))
        col_media.set_resizable(True)

        thumb_renderer = Gtk.CellRendererPixbuf()
        thumb_renderer.set_property("xpad", 4)
        thumb_renderer.set_property("ypad", 2)
        col_media.pack_start(thumb_renderer, False)
        col_media.add_attribute(thumb_renderer, "pixbuf", 6)

        media_name_renderer = Gtk.CellRendererText()
        col_media.pack_start(media_name_renderer, True)
        col_media.add_attribute(media_name_renderer, "text", 3)

        self.files_tree.append_column(col_media)

        self.files_tree.get_selection().connect("changed", self.on_file_selected)

        scroll_files = Gtk.ScrolledWindow()
        scroll_files.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroll_files.add(self.files_tree)
        left_vbox.pack_start(scroll_files, True, True, 0)

        left_btns_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        left_vbox.pack_start(left_btns_box, False, False, 0)

        self.btn_paste = Gtk.Button.new_with_mnemonic(_("_New .tracks from Clipboard"))
        self.btn_paste.set_tooltip_text(
            _("Parse timestamps from copied YouTube description (Alt+N)")
        )
        self.btn_paste.set_sensitive(False)
        self.btn_paste.connect("clicked", self.on_create_tracks_from_clipboard)
        left_btns_box.pack_start(self.btn_paste, True, True, 0)

        self.btn_clear_tracks = Gtk.Button.new_with_mnemonic(_("_Clear"))
        self.btn_clear_tracks.set_tooltip_text(
            _("Delete the tracklist file for the selected media (Alt+C)")
        )
        self.btn_clear_tracks.set_sensitive(False)
        self.btn_clear_tracks.connect("clicked", self.on_clear_tracks_clicked)
        left_btns_box.pack_end(self.btn_clear_tracks, False, False, 0)

        # RIGHT PANE: ID3 tags and tracklist table
        right_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        right_vbox.set_margin_start(10)
        self.paned.pack2(right_vbox, True, True)

        lbl_right = Gtk.Label(xalign=0)
        lbl_right.set_markup(
            f"<b>{GLib.markup_escape_text(_('Tracklist & ID3 Tags:'))}</b>"
        )
        right_vbox.pack_start(lbl_right, False, False, 0)

        tags_grid = Gtk.Grid(column_spacing=8, row_spacing=6)
        right_vbox.pack_start(tags_grid, False, False, 0)

        lbl_artist = Gtk.Label.new_with_mnemonic(_("Ar_tist:"))
        lbl_artist.set_xalign(0)
        self.entry_artist = Gtk.Entry(hexpand=True)
        self.entry_artist.set_tooltip_text(
            _("Default Artist ID3 tag (Alt+T, Esc to return to lists)")
        )
        self.entry_artist.connect("key-press-event", self._on_id3_widget_key_press)
        self.entry_artist.connect("focus-out-event", self._on_entry_focus_out)
        lbl_artist.set_mnemonic_widget(self.entry_artist)
        tags_grid.attach(lbl_artist, 0, 0, 1, 1)
        tags_grid.attach(self.entry_artist, 1, 0, 1, 1)

        lbl_album = Gtk.Label.new_with_mnemonic(_("A_lbum:"))
        lbl_album.set_xalign(0)
        self.entry_album = Gtk.Entry(hexpand=True)
        self.entry_album.set_tooltip_text(
            _("Album ID3 tag and output subfolder name (Alt+L, Esc to return to lists)")
        )
        self.entry_album.connect("key-press-event", self._on_id3_widget_key_press)
        self.entry_album.connect("focus-out-event", self._on_entry_focus_out)
        lbl_album.set_mnemonic_widget(self.entry_album)
        tags_grid.attach(lbl_album, 0, 1, 1, 1)
        tags_grid.attach(self.entry_album, 1, 1, 1, 1)

        fade_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl_fade_in = Gtk.Label.new_with_mnemonic(_("Fade _In (sec):"))
        fade_box.pack_start(lbl_fade_in, False, False, 0)
        self.spin_fade_in = Gtk.SpinButton.new_with_range(0, 30, 1)
        self.spin_fade_in.set_value(self.config.fade_in)
        self.spin_fade_in.set_tooltip_text(
            _("Fade-in duration in seconds (Alt+I, digits or +/-, Esc to return)")
        )
        self.spin_fade_in.connect("key-press-event", self._on_id3_widget_key_press)
        self.spin_fade_in.connect("focus-out-event", self._on_entry_focus_out)
        lbl_fade_in.set_mnemonic_widget(self.spin_fade_in)
        fade_box.pack_start(self.spin_fade_in, False, False, 0)

        lbl_fade_out = Gtk.Label.new_with_mnemonic(_("Fade O_ut (sec):"))
        fade_box.pack_start(lbl_fade_out, False, False, 0)
        self.spin_fade_out = Gtk.SpinButton.new_with_range(0, 30, 1)
        self.spin_fade_out.set_value(self.config.fade_out)
        self.spin_fade_out.set_tooltip_text(
            _("Fade-out duration in seconds (Alt+U, digits or +/-, Esc to return)")
        )
        self.spin_fade_out.connect("key-press-event", self._on_id3_widget_key_press)
        self.spin_fade_out.connect("focus-out-event", self._on_entry_focus_out)
        lbl_fade_out.set_mnemonic_widget(self.spin_fade_out)
        fade_box.pack_start(self.spin_fade_out, False, False, 0)
        tags_grid.attach(fade_box, 1, 2, 1, 1)

        # Tracks table: [ #, Start, End, Artist, Title ]
        self.tracks_store = Gtk.ListStore(str, str, str, str, str)
        self.tracks_tree = Gtk.TreeView(model=self.tracks_store)
        self.tracks_tree.set_enable_search(False)
        self.tracks_tree.set_activate_on_single_click(False)
        self.tracks_tree.get_style_context().add_class("dim-inactive")
        self.tracks_tree.set_tooltip_text(
            _(
                "Double-click or press Enter to preview 10 sec via ffplay (Tab to switch lists)"
            )
        )
        self.tracks_tree.connect("row-activated", self.on_track_preview)
        self.tracks_tree.connect("focus-in-event", self._on_tracks_tree_focus_in)

        for idx, col_title in enumerate(
            [_("#"), _("Start"), _("End"), _("Artist"), _("Title")]
        ):
            col = Gtk.TreeViewColumn(col_title, Gtk.CellRendererText(), text=idx)
            col.set_resizable(True)
            self.tracks_tree.append_column(col)

        scroll_tracks = Gtk.ScrolledWindow()
        scroll_tracks.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroll_tracks.add(self.tracks_tree)
        right_vbox.pack_start(scroll_tracks, True, True, 0)

        # --- BOTTOM BAR ---
        bottom_hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        main_vbox.pack_end(bottom_hbox, False, False, 0)

        self.preview_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        self.btn_stop_preview = Gtk.Button(label=_("Stop Preview"))
        self.btn_stop_preview.set_tooltip_text(_("Stop audio preview (Esc)"))
        self.btn_stop_preview.connect("clicked", lambda btn: self.stop_preview())
        self.preview_box.pack_start(self.btn_stop_preview, False, False, 0)

        self.preview_spinner = Gtk.Spinner()
        self.preview_box.pack_start(self.preview_spinner, False, False, 0)

        self.lbl_preview_status = Gtk.Label(xalign=0)
        self.lbl_preview_status.set_ellipsize(3)
        self.preview_box.pack_start(self.lbl_preview_status, True, True, 0)

        bottom_hbox.pack_start(self.preview_box, True, True, 0)

        self.btn_extract = Gtk.Button.new_with_mnemonic(_("_Split Tracks..."))
        self.btn_extract.set_tooltip_text(_("Extract and tag MP3 tracks (Alt+S)"))
        self.btn_extract.get_style_context().add_class("suggested-action")
        self.btn_extract.set_sensitive(False)
        self.btn_extract.connect("clicked", self.on_extract_clicked)
        bottom_hbox.pack_end(self.btn_extract, False, False, 0)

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

    def _sync_header_checkbox_and_extract_btn(self):
        ready_rows = [r for r in self.files_store if r[1]]
        checked_rows = [r for r in ready_rows if r[0]]

        if not ready_rows:
            self.header_check.set_inconsistent(False)
            self.header_check.set_active(False)
        elif len(checked_rows) == 0:
            self.header_check.set_inconsistent(False)
            self.header_check.set_active(False)
        elif len(checked_rows) == len(ready_rows):
            self.header_check.set_inconsistent(False)
            self.header_check.set_active(True)
        else:
            self.header_check.set_inconsistent(True)

        if checked_rows:
            self.btn_extract.set_label(
                _("_Split Selected ({count})...").format(count=len(checked_rows))
            )
            self.btn_extract.set_sensitive(True)
        else:
            self.btn_extract.set_label(_("_Split Tracks..."))
            self.btn_extract.set_sensitive(len(self.parsed_tracks) > 0)

    def _on_thumb_size_changed(self):
        if self.config.work_dir and os.path.isdir(self.config.work_dir):
            self.load_directory(self.config.work_dir, preserve_selection=True)

    def on_about_clicked(self, button):
        about = Gtk.AboutDialog(transient_for=self, modal=True)
        about.set_program_name("SplitTracks")
        about.set_version(f"{APP_VERSION} ({_('Built:')} {APP_BUILD_DATE})")
        about.set_comments(_("Split media mixes into tagged MP3 tracks"))
        about.set_website("https://github.com")
        about.set_website_label("GitHub Repository")
        about.set_authors(["MrAlexDeveloper"])
        about.set_license_type(Gtk.License.MIT_X11)
        about.set_logo_icon_name("audio-x-generic")

        content = about.get_content_area()
        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        info_box.set_margin_start(24)
        info_box.set_margin_end(24)
        info_box.set_margin_top(6)
        info_box.set_margin_bottom(6)

        lbl_req = Gtk.Label(xalign=0)
        lbl_req.set_line_wrap(True)
        lbl_req.set_max_width_chars(52)
        lbl_req.set_text(
            _(
                "Requires a matching '<media_name>.tracks' file next to the media file "
                "(or created from clipboard)."
            )
        )
        info_box.pack_start(lbl_req, False, False, 0)

        lbl_fmt_title = Gtk.Label(xalign=0)
        lbl_fmt_title.set_markup(
            f"<b>{GLib.markup_escape_text(_('Format example:'))}</b>"
        )
        info_box.pack_start(lbl_fmt_title, False, False, 0)

        lbl_fmt_code = Gtk.Label(xalign=0)
        lbl_fmt_code.set_selectable(True)
        lbl_fmt_code.set_markup(
            "<tt>00:00:00 00:05:12 Track Title\n"
            "00:05:12 00:10:45 Artist - Track Title</tt>"
        )
        info_box.pack_start(lbl_fmt_code, False, False, 0)

        content.pack_start(info_box, False, False, 0)
        content.show_all()

        about.run()
        about.destroy()

    def on_select_work_dir(self, button):
        dialog = Gtk.FileChooserDialog(
            title=_("Select Working Folder"),
            parent=self,
            action=Gtk.FileChooserAction.SELECT_FOLDER,
        )
        dialog.add_buttons(
            _("Cancel"),
            Gtk.ResponseType.CANCEL,
            _("Open"),
            Gtk.ResponseType.OK,
        )
        if os.path.isdir(self.config.work_dir):
            dialog.set_current_folder(self.config.work_dir)

        if dialog.run() == Gtk.ResponseType.OK:
            folder = dialog.get_current_folder() or dialog.get_filename()
            self.config.work_dir = folder
            self.config.save()
            self.load_directory(folder, preserve_selection=False)
        dialog.destroy()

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
        self.btn_clear_tracks.set_sensitive(False)
        self.btn_paste.set_sensitive(False)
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
            return

        new_idx = model.get_path(treeiter).get_indices()[0]
        _, _, _, _, media_path, tracks_path, _ = model[treeiter]

        is_same_media = media_path == self.current_media
        self._saved_media_index = new_idx

        if is_same_media:
            return

        self._saved_track_index = 0
        self.current_media = media_path
        self.current_tracks_file = tracks_path if tracks_path else None

        self.btn_paste.set_sensitive(True)
        stem = os.path.splitext(os.path.basename(media_path))[0]
        artist, album = parse_filename_tags(stem)
        self.entry_artist.set_text(artist)
        self.entry_album.set_text(album)
        self._clear_all_entry_selections()

        self.tracks_store.clear()
        self.parsed_tracks.clear()

        if self.current_tracks_file and os.path.isfile(self.current_tracks_file):
            self.parsed_tracks = parse_tracks_file(self.current_tracks_file, artist)
            for idx, (st, en, tr_art, tr_tit) in enumerate(self.parsed_tracks, start=1):
                self.tracks_store.append([f"{idx:02d}", st, en, tr_art, tr_tit])

            if self.current_tracks_file and os.path.isfile(self.current_tracks_file):
                self.parsed_tracks = parse_tracks_file(self.current_tracks_file, artist)
                for idx, (st, en, tr_art, tr_tit) in enumerate(
                    self.parsed_tracks, start=1
                ):
                    self.tracks_store.append([f"{idx:02d}", st, en, tr_art, tr_tit])
                self.btn_clear_tracks.set_sensitive(True)
                if len(self.tracks_store) > 0:
                    first_track = Gtk.TreePath.new_from_indices([0])
                    self.tracks_tree.get_selection().select_path(first_track)
                    self.tracks_tree.scroll_to_cell(first_track, None, False, 0.0, 0.0)
            else:
                self.btn_clear_tracks.set_sensitive(False)

            self._sync_header_checkbox_and_extract_btn()

            self.btn_clear_tracks.set_sensitive(True)
        else:
            self.btn_clear_tracks.set_sensitive(False)

        self._sync_header_checkbox_and_extract_btn()

    def on_create_tracks_from_clipboard(self, button):
        if not self.current_media:
            return
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        text = clipboard.wait_for_text()
        if not text:
            self.show_dialog(
                Gtk.MessageType.INFO,
                _("Clipboard Empty"),
                _("Copy the tracklist from the YouTube description first."),
            )
            return

        stem = os.path.splitext(self.current_media)[0]
        target_tracks = f"{stem}.tracks"
        if os.path.isfile(target_tracks):
            if not self.ask_confirm(
                _("Overwrite Tracklist?"),
                _(
                    "A tracklist file already exists for:\n\n'{name}'\n\nDo you want to overwrite it with clipboard data?"
                ).format(name=os.path.basename(self.current_media)),
                confirm_label=_("_Overwrite"),
                destructive=True,
            ):
                return

        count, duration_ok = generate_tracks_from_text(text, self.current_media)
        if count == 0:
            self.show_dialog(
                Gtk.MessageType.WARNING,
                _("No Timestamps Found"),
                _("Could not detect any track timestamps in the clipboard text."),
            )
            return

        self.load_directory(self.config.work_dir, preserve_selection=True)
        self._focus_files_tree()

        if not duration_ok:
            self.show_dialog(
                Gtk.MessageType.WARNING,
                _("Media Duration Unknown"),
                _(
                    "Could not detect exact media duration via 'ffprobe'.\n\n"
                    "The last track was given a default 5-minute length. "
                    "Install 'ffmpeg' for accurate end timestamps."
                ),
            )

    def on_clear_tracks_clicked(self, button):
        if not self.current_tracks_file or not os.path.isfile(self.current_tracks_file):
            return

        if not self.ask_confirm(
            _("Delete Tracklist File?"),
            _(
                "You are about to delete the tracklist file:\n\n'{file}'\n\nThe source media file will NOT be touched.\n\nContinue?"
            ).format(file=os.path.basename(self.current_tracks_file)),
            confirm_label=_("_Delete"),
            destructive=True,
        ):
            return

        try:
            os.remove(self.current_tracks_file)
        except OSError as e:
            self.show_dialog(Gtk.MessageType.ERROR, _("Error"), str(e))
            return

        self.load_directory(self.config.work_dir, preserve_selection=True)
        self._focus_files_tree()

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

    def on_media_preview(self, treeview, path, _column):
        row = self.files_store[path]
        media_path = row[4]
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

    @staticmethod
    def _format_mmss(sec):
        sec = max(0, int(sec))
        return f"{sec // 60:02d}:{sec % 60:02d}"

    def on_track_preview(self, treeview, path, _column):
        if not self.current_media or not os.path.isfile(self.current_media):
            return
        if "ffplay" in get_missing_ffmpeg_tools():
            prompt_install_ffmpeg(self, _build_modern_dialog, _)
            return

        self.stop_all_playback()
        row = self.tracks_store[path]
        track_num, start_time, end_time, _artist, title = (
            row[0],
            row[1],
            row[2],
            row[3],
            row[4],
        )
        duration = max(1, to_seconds(end_time) - to_seconds(start_time))
        label = f"{track_num}. {title}"

        try:
            self.preview_proc = subprocess.Popen(
                [
                    "ffplay",
                    "-nodisp",
                    "-vn",
                    "-autoexit",
                    "-loglevel",
                    "error",
                    "-ss",
                    start_time,
                    "-t",
                    str(duration),
                    self.current_media,
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
            )
            self._preview_elapsed = 0.0
            self._preview_total = duration
            self._preview_label = label
            self.lbl_preview_status.set_text(
                _("Playing ({cur}/{tot}): {name}").format(
                    cur=self._format_mmss(0),
                    tot=self._format_mmss(duration),
                    name=label,
                )
            )
            self.preview_box.show_all()
            self.preview_spinner.start()
            GLib.timeout_add(250, self._poll_preview_proc)
        except OSError as e:
            self.show_dialog(Gtk.MessageType.ERROR, _("Preview Error"), str(e))

    def _poll_preview_proc(self):
        if self.preview_proc is None:
            self._hide_preview_indicator()
            return False

        ret = self.preview_proc.poll()
        if ret is not None:
            proc = self.preview_proc
            self.preview_proc = None
            self._hide_preview_indicator()
            if ret > 0:
                err_text = proc.stderr.read().strip() if proc.stderr else ""
                self.show_dialog(
                    Gtk.MessageType.ERROR,
                    _("Preview Error"),
                    err_text or f"ffplay exited with code {ret}",
                )
            return False

        self._preview_elapsed = min(
            float(self._preview_total), self._preview_elapsed + 0.25
        )
        self.lbl_preview_status.set_text(
            _("Playing ({cur}/{tot}): {name}").format(
                cur=self._format_mmss(self._preview_elapsed),
                tot=self._format_mmss(self._preview_total),
                name=self._preview_label,
            )
        )
        return True

    def _hide_preview_indicator(self):
        if hasattr(self, "preview_spinner"):
            self.preview_spinner.stop()
        if hasattr(self, "preview_box"):
            self.preview_box.hide()

    def stop_preview(self):
        self._terminate_proc_group(self.preview_proc)
        self.preview_proc = None
        self._hide_preview_indicator()

    def _build_batch_jobs(self, chosen_root):
        """Формирует список задач (media_path, out_dir, album, tracks) для пакета или одного файла."""
        checked = self._get_checked_ready_rows()
        jobs = []

        if checked:
            for row in checked:
                media_path = row[4]
                tracks_path = row[5]
                stem = os.path.splitext(os.path.basename(media_path))[0]
                if media_path == self.current_media:
                    artist = self.entry_artist.get_text().strip()
                    album = self.entry_album.get_text().strip() or stem
                    tracks = list(self.parsed_tracks)
                else:
                    artist, parsed_album = parse_filename_tags(stem)
                    album = parsed_album or stem
                    tracks = parse_tracks_file(tracks_path, artist)
                if tracks:
                    safe_folder = sanitize_filename(stem) or stem
                    out_dir = os.path.join(chosen_root, safe_folder)
                    jobs.append((media_path, out_dir, album, tracks))
        elif self.parsed_tracks and self.current_media:
            stem = os.path.splitext(os.path.basename(self.current_media))[0]
            album = self.entry_album.get_text().strip() or stem
            safe_folder = sanitize_filename(stem) or stem
            out_dir = os.path.join(chosen_root, safe_folder)
            jobs.append((self.current_media, out_dir, album, list(self.parsed_tracks)))

        return jobs

    def on_extract_clicked(self, button):
        if self.is_processing:
            return
        if "ffmpeg" in get_missing_ffmpeg_tools():
            prompt_install_ffmpeg(self, _build_modern_dialog, _)
            return

        checked = self._get_checked_ready_rows()
        if not checked and (not self.parsed_tracks or not self.current_media):
            return

        dialog = Gtk.FileChooserDialog(
            title=_("Select Root Output Folder"),
            parent=self,
            action=Gtk.FileChooserAction.SELECT_FOLDER,
        )
        dialog.add_buttons(
            _("Cancel"),
            Gtk.ResponseType.CANCEL,
            _("Save Here"),
            Gtk.ResponseType.OK,
        )

        default_root = self.config.export_root or (
            os.path.dirname(self.current_media)
            if self.current_media
            else os.path.expanduser("~")
        )
        if os.path.isdir(default_root):
            dialog.set_current_folder(default_root)

        if dialog.run() != Gtk.ResponseType.OK:
            dialog.destroy()
            return

        chosen_root = dialog.get_current_folder() or dialog.get_filename()
        self.config.export_root = chosen_root
        self.config.fade_in = int(self.spin_fade_in.get_value())
        self.config.fade_out = int(self.spin_fade_out.get_value())
        self.config.save()
        dialog.destroy()

        jobs = self._build_batch_jobs(chosen_root)
        if not jobs:
            return

        existing_dirs = [
            out_dir for _, out_dir, _, _ in jobs if os.path.exists(out_dir)
        ]
        if existing_dirs:
            preview_list = "\n".join(f"• {p}" for p in existing_dirs[:8])
            if len(existing_dirs) > 8:
                preview_list += f"\n• ... (+{len(existing_dirs) - 8})"
            if not self.ask_confirm(
                _("Output Folders Already Exist"),
                _(
                    "The following output directories already exist:\n\n{paths}\n\n"
                    "Existing MP3 files inside may be overwritten.\n\nContinue?"
                ).format(paths=preview_list),
                confirm_label=_("_Continue"),
                destructive=False,
            ):
                return

        self.start_batch_extraction(chosen_root, jobs)

    def start_batch_extraction(self, chosen_root, jobs):
        self.is_processing = True
        self.btn_extract.set_sensitive(False)

        fade_in = int(self.spin_fade_in.get_value())
        fade_out = int(self.spin_fade_out.get_value())
        total_all_tracks = sum(len(t) for _, _, _, t in jobs)
        total_jobs = len(jobs)

        progress_dlg = ProgressDialog(self, self.config, total_all_tracks)

        def worker():
            succeeded = 0
            global_idx = 0
            errors = []

            for job_idx, (media_path, out_dir, album, tracks) in enumerate(
                jobs, start=1
            ):
                if progress_dlg.cancelled:
                    break
                os.makedirs(out_dir, exist_ok=True)
                total_in_album = len(tracks)
                batch_prefix = f"[{job_idx}/{total_jobs}]" if total_jobs > 1 else ""

                for tr_idx, (start, end, artist, title) in enumerate(tracks, start=1):
                    if progress_dlg.cancelled:
                        break
                    global_idx += 1
                    GLib.idle_add(
                        progress_dlg.update_state,
                        global_idx,
                        total_all_tracks,
                        title,
                        batch_prefix,
                    )
                    ok, err_msg = extract_single_track(
                        media_path,
                        out_dir,
                        tr_idx,
                        total_in_album,
                        start,
                        end,
                        artist,
                        album,
                        title,
                        fade_in,
                        fade_out,
                    )
                    if ok:
                        succeeded += 1
                    else:
                        errors.append(
                            f"{os.path.basename(media_path)} #{tr_idx:02d} {title}: {err_msg}"
                        )

            was_cancelled = progress_dlg.cancelled
            target_display = jobs[0][1] if total_jobs == 1 else chosen_root
            GLib.idle_add(
                self.on_extraction_finished,
                progress_dlg,
                target_display,
                succeeded,
                total_all_tracks,
                was_cancelled,
                errors,
            )

        threading.Thread(target=worker, daemon=True).start()

    def on_extraction_finished(
        self, progress_dlg, out_dir, succeeded, total, was_cancelled, errors
    ):
        progress_dlg.save_and_destroy()
        self.is_processing = False
        self._sync_header_checkbox_and_extract_btn()

        if was_cancelled:
            self.show_dialog(
                Gtk.MessageType.WARNING,
                _("Conversion Cancelled"),
                _(
                    "Splitting was cancelled.\n\nExtracted {done} of {total} tracks in:\n\n{path}"
                ).format(done=succeeded, total=total, path=out_dir),
            )
        elif errors:
            first_err = errors[0]
            self.show_dialog(
                Gtk.MessageType.ERROR,
                _("Completed with Errors"),
                _(
                    "Extracted {done} of {total} tracks to:\n{path}\n\n"
                    "Failed tracks: {failed}\nFirst error: {err}"
                ).format(
                    done=succeeded,
                    total=total,
                    path=out_dir,
                    failed=len(errors),
                    err=first_err,
                ),
            )
        else:
            self.show_dialog(
                Gtk.MessageType.INFO,
                _("Conversion Complete"),
                _("Successfully extracted {total} tracks to:\n\n{path}").format(
                    total=total, path=out_dir
                ),
            )

    def show_dialog(self, msg_type, primary_text, secondary_text):
        icon_map = {
            Gtk.MessageType.ERROR: "dialog-error",
            Gtk.MessageType.WARNING: "dialog-warning",
            Gtk.MessageType.QUESTION: "dialog-question",
            Gtk.MessageType.INFO: "dialog-information",
        }
        title_map = {
            Gtk.MessageType.ERROR: _("Error"),
            Gtk.MessageType.WARNING: _("Warning"),
            Gtk.MessageType.QUESTION: _("Confirmation"),
            Gtk.MessageType.INFO: _("Information"),
        }
        dlg = _build_modern_dialog(
            parent=self,
            win_title=title_map.get(msg_type, "SplitTracks"),
            primary_text=primary_text,
            secondary_text=secondary_text,
            icon_name=icon_map.get(msg_type, "dialog-information"),
            buttons=[(_("_OK"), Gtk.ResponseType.OK, "suggested-action")],
            default_response=Gtk.ResponseType.OK,
        )
        dlg.run()
        dlg.destroy()

    def ask_confirm(
        self, primary_text, secondary_text, confirm_label=None, destructive=False
    ):
        if confirm_label is None:
            confirm_label = _("_Yes")
        style_class = "destructive-action" if destructive else "suggested-action"
        dlg = _build_modern_dialog(
            parent=self,
            win_title=_("Confirmation"),
            primary_text=primary_text,
            secondary_text=secondary_text,
            icon_name="dialog-question" if not destructive else "dialog-warning",
            buttons=[
                (_("_Cancel"), Gtk.ResponseType.NO, None),
                (confirm_label, Gtk.ResponseType.YES, style_class),
            ],
            default_response=Gtk.ResponseType.YES,
        )
        resp = dlg.run()
        dlg.destroy()
        return resp == Gtk.ResponseType.YES

    def _on_work_dir_entry_activate(self, entry):
        path = os.path.expanduser(entry.get_text().strip())
        if path and os.path.isdir(path):
            self.config.work_dir = path
            self.config.save()
            self.load_directory(path, preserve_selection=False)
            self._focus_files_tree()
        else:
            entry.set_text(self.config.work_dir or "")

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

    def _show_file_context_menu(self, event, media_path):
        menu = Gtk.Menu()
        item_open_loc = Gtk.MenuItem(label=_("Open File Location"))
        item_open_loc.connect(
            "activate", lambda _w: self._open_file_location(media_path)
        )
        menu.append(item_open_loc)
        menu.show_all()
        menu.popup_at_pointer(event)

    def _open_file_location(self, media_path):
        if not media_path or not os.path.exists(media_path):
            return
        folder = os.path.dirname(media_path)
        uri = Gio.File.new_for_path(media_path).get_uri()

        # 1. Пробуем стандартный D-Bus FileManager1 (Thunar/Nautilus выделят конкретный файл)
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

        # 2. Запасной вариант: открываем каталог через xdg-open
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


class SplitTracksApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.custom.splittracks")
        self.window = None

    def do_activate(self):
        if not self.window:
            self.window = SplitTracksWindow()
            self.window.set_application(self)
        self.window.show_all()
        self.window._hide_preview_indicator()
        self.window.present()


if __name__ == "__main__":
    app = SplitTracksApp()
    app.run(sys.argv)
