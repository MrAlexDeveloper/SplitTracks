# st_menubar.py

import os
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from st_dialogs import show_about_dialog
from st_formats import OUTPUT_FORMATS, get_output_format_spec
from st_i18n import _
from st_settings import build_settings_submenu
from st_guide import show_user_guide_dialog


class MenuBarMixin:
    """GTK3 MenuBar (File, Tracks, Help) with shortcut labels and UI state sync."""

    def _init_menubar_state(self):
        self._syncing_edit_state = False
        self._syncing_mute_menu = False

    @staticmethod
    def _create_menu_item(
        label,
        callback=None,
        accel_group=None,
        accel_str=None,
        display_only_text=None,
    ):
        item = Gtk.MenuItem.new_with_mnemonic(label)
        if accel_group is not None and accel_str:
            keyval, mods = Gtk.accelerator_parse(accel_str)
            if keyval != 0:
                item.add_accelerator(
                    "activate", accel_group, keyval, mods, Gtk.AccelFlags.VISIBLE
                )
        elif display_only_text:
            old_child = item.get_child()
            if old_child:
                item.remove(old_child)
            hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
            lbl_left = Gtk.Label.new_with_mnemonic(label)
            lbl_left.set_xalign(0)
            lbl_right = Gtk.Label(label=display_only_text)
            lbl_right.set_xalign(1)
            lbl_right.get_style_context().add_class("accelerator")
            hbox.pack_start(lbl_left, True, True, 0)
            hbox.pack_end(lbl_right, False, False, 0)
            item.add(hbox)

        if callback is not None:
            item.connect("activate", callback)
        return item

    def _on_menu_mute_toggled(self, check_item):
        if getattr(self, "_syncing_mute_menu", False):
            return
        self._syncing_mute_menu = True
        try:
            if check_item.get_active() != self._preview_muted:
                self._toggle_preview_mute()
        finally:
            self._syncing_mute_menu = False

    def _build_menubar(self) -> Gtk.MenuBar:
        accel_group = Gtk.AccelGroup()
        self.add_accel_group(accel_group)

        self.menubar = Gtk.MenuBar()

        # === FILE ===
        self.mi_file_root = Gtk.MenuItem.new_with_mnemonic(_("_File"))
        file_menu = Gtk.Menu()
        self.mi_file_root.set_submenu(file_menu)

        self.mi_open_folder = self._create_menu_item(
            _("_Open folder"),
            self.on_select_work_dir,
            accel_group=accel_group,
            accel_str="<Control>o",
        )
        file_menu.append(self.mi_open_folder)

        self.mi_settings = self._create_menu_item(
            _("_Settings"),
            None,
            accel_group=accel_group,
            accel_str="<Control><Alt>s",
        )
        self.mi_settings.set_submenu(
            build_settings_submenu(
                config=self.config,
                on_thumb_size_changed_cb=self._on_thumb_size_changed,
                on_restart_requested_cb=self._restart_for_language_change,
            )
        )
        file_menu.append(self.mi_settings)

        file_menu.append(Gtk.SeparatorMenuItem())

        self.mi_exit = self._create_menu_item(
            _("E_xit"),
            self._on_exit_clicked,
            accel_group=accel_group,
            accel_str="<Control>q",
        )
        file_menu.append(self.mi_exit)

        self.menubar.append(self.mi_file_root)

        # === TRACKS ===
        self.mi_tracks_root = Gtk.MenuItem.new_with_mnemonic(_("_Tracks"))
        tracks_menu = Gtk.Menu()
        self.mi_tracks_root.set_submenu(tracks_menu)

        self.mi_new_tracks = self._create_menu_item(
            _("_New .tracks from Clipboard"),
            self.on_create_tracks_from_clipboard,
        )
        tracks_menu.append(self.mi_new_tracks)

        self.mi_remove_tracks = self._create_menu_item(
            _("_Remove tracklist"),
            self.on_clear_tracks_clicked,
        )
        tracks_menu.append(self.mi_remove_tracks)

        tracks_menu.append(Gtk.SeparatorMenuItem())

        mi_fmt_root = Gtk.MenuItem.new_with_mnemonic(_("Output _Format"))
        fmt_sub = Gtk.Menu()
        group_fmt = None
        for fmt_item in OUTPUT_FORMATS:
            fmt_id = fmt_item["id"]
            r_item = Gtk.RadioMenuItem.new_with_label(group_fmt, fmt_item["menu_label"])
            if group_fmt is None:
                group_fmt = r_item.get_group()
            r_item.set_active(self.config.output_format == fmt_id)
            r_item.connect("toggled", self._on_output_format_toggled, fmt_id)
            fmt_sub.append(r_item)

        fmt_sub.append(Gtk.SeparatorMenuItem())

        self.mi_embed_cover = Gtk.CheckMenuItem.new_with_mnemonic(_("Embed _Cover Art"))
        self.mi_embed_cover.set_active(self.config.embed_cover)
        self.mi_embed_cover.connect("toggled", self._on_embed_cover_toggled)
        fmt_sub.append(self.mi_embed_cover)

        mi_fmt_root.set_submenu(fmt_sub)
        tracks_menu.append(mi_fmt_root)

        tracks_menu.append(Gtk.SeparatorMenuItem())

        self.mi_play = self._create_menu_item(
            _("_Play"),
            self._on_menu_play_clicked,
            display_only_text="Space",
        )
        tracks_menu.append(self.mi_play)

        self.mi_pause_stop = self._create_menu_item(
            _("Pa_use / Stop"),
            self._on_menu_pause_stop_clicked,
            display_only_text="Esc",
        )
        tracks_menu.append(self.mi_pause_stop)

        # Volume submenu
        mi_vol_root = Gtk.MenuItem.new_with_mnemonic(_("_Volume"))
        vol_sub = Gtk.Menu()

        self.mi_vol_up = self._create_menu_item(
            _("Volume _Up"),
            lambda _w: self._adjust_preview_volume(5),
            display_only_text="+",
        )
        vol_sub.append(self.mi_vol_up)

        self.mi_vol_down = self._create_menu_item(
            _("Volume _Down"),
            lambda _w: self._adjust_preview_volume(-5),
            display_only_text="-",
        )
        vol_sub.append(self.mi_vol_down)

        vol_sub.append(Gtk.SeparatorMenuItem())

        self.mi_mute = Gtk.CheckMenuItem.new_with_mnemonic(_("_Mute"))
        old_child = self.mi_mute.get_child()
        if old_child:
            self.mi_mute.remove(old_child)
        hbox_mute = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        lbl_mute_l = Gtk.Label.new_with_mnemonic(_("_Mute"))
        lbl_mute_l.set_xalign(0)
        lbl_mute_r = Gtk.Label(label="M")
        lbl_mute_r.set_xalign(1)
        lbl_mute_r.get_style_context().add_class("accelerator")
        hbox_mute.pack_start(lbl_mute_l, True, True, 0)
        hbox_mute.pack_end(lbl_mute_r, False, False, 0)
        self.mi_mute.add(hbox_mute)
        self.mi_mute.set_active(self._preview_muted)
        self.mi_mute.connect("toggled", self._on_menu_mute_toggled)
        vol_sub.append(self.mi_mute)

        mi_vol_root.set_submenu(vol_sub)
        tracks_menu.append(mi_vol_root)

        tracks_menu.append(Gtk.SeparatorMenuItem())

        self.mi_edit_tracks = Gtk.CheckMenuItem.new_with_mnemonic(
            _("_Activate tracks time editing")
        )
        key_f2, mod_f2 = Gtk.accelerator_parse("F2")
        if key_f2 != 0:
            self.mi_edit_tracks.add_accelerator(
                "activate", accel_group, key_f2, mod_f2, Gtk.AccelFlags.VISIBLE
            )
        self.mi_edit_tracks.connect("toggled", self._on_menu_edit_toggled)
        tracks_menu.append(self.mi_edit_tracks)

        self.mi_split_tracks = self._create_menu_item(
            _("_Split Tracks"),
            self.on_extract_clicked,
            accel_group=accel_group,
            accel_str="<Alt>s",
        )
        tracks_menu.append(self.mi_split_tracks)

        self.menubar.append(self.mi_tracks_root)

        # === HELP ===
        self.mi_help_root = Gtk.MenuItem.new_with_mnemonic(_("_Help"))
        help_menu = Gtk.Menu()
        self.mi_help_root.set_submenu(help_menu)

        self.mi_guide = self._create_menu_item(
            _("_User Guide"),
            lambda _w: show_user_guide_dialog(self),
            accel_group=accel_group,
            accel_str="F1",
        )
        help_menu.append(self.mi_guide)

        help_menu.append(Gtk.SeparatorMenuItem())

        self.mi_about = self._create_menu_item(
            _("_About"),
            lambda _w: show_about_dialog(self),
        )
        help_menu.append(self.mi_about)

        self.menubar.append(self.mi_help_root)

        return self.menubar

    def _on_output_format_toggled(self, radio_item, fmt_id):
        if not radio_item.get_active() or self.config.output_format == fmt_id:
            return
        self.config.output_format = fmt_id
        self.config.save()
        if hasattr(self, "_update_output_status_bar"):
            self._update_output_status_bar()

    def _on_embed_cover_toggled(self, check_item):
        self.config.embed_cover = check_item.get_active()
        self.config.save()
        if hasattr(self, "_update_output_status_bar"):
            self._update_output_status_bar()

    def _open_settings_menu_from_shortcut(self):
        if hasattr(self, "menubar") and hasattr(self, "mi_file_root"):
            self.menubar.select_item(self.mi_file_root)
            self.mi_file_root.get_submenu().select_item(self.mi_settings)

    def _on_menu_play_clicked(self, _item):
        if self.is_processing:
            return
        if self.preview_box.get_sensitive() and self._preview_total > 0:
            if self._preview_paused:
                self._on_play_pause_clicked(None)
            return
        if self.current_media and os.path.isfile(self.current_media):
            self._play_media_file(self.current_media)

    def _on_menu_pause_stop_clicked(self, _item):
        if self.is_processing:
            return
        if self.preview_proc and self.preview_proc.poll() is None:
            self._on_play_pause_clicked(None)
        elif self.preview_box.get_sensitive() and self._preview_paused:
            self.stop_preview()
        elif self.external_player_proc and self.external_player_proc.poll() is None:
            self.stop_external_player()
        self._sync_menu_sensitivity()

    def _on_menu_edit_toggled(self, check_item):
        if self._syncing_edit_state:
            return
        self._syncing_edit_state = True
        try:
            self.btn_edit_track.set_active(check_item.get_active())
        finally:
            self._syncing_edit_state = False

    def _sync_menu_sensitivity(self):
        if not hasattr(self, "mi_new_tracks"):
            return

        spec = get_output_format_spec(self.config.output_format)
        if hasattr(self, "mi_embed_cover"):
            self.mi_embed_cover.set_sensitive(spec["supports_cover"])

        has_media = bool(self.current_media and os.path.isfile(self.current_media))
        has_tracks_file = bool(
            self.current_tracks_file and os.path.isfile(self.current_tracks_file)
        )
        can_edit = bool(
            hasattr(self, "btn_edit_track") and self.btn_edit_track.get_sensitive()
        )
        can_split = bool(
            hasattr(self, "btn_extract") and self.btn_extract.get_sensitive()
        )
        preview_ready = bool(
            hasattr(self, "preview_box")
            and self.preview_box.get_sensitive()
            and self._preview_total > 0
        )

        self.mi_new_tracks.set_sensitive(has_media and not self.is_processing)
        self.mi_remove_tracks.set_sensitive(has_tracks_file and not self.is_processing)
        self.mi_edit_tracks.set_sensitive(can_edit and not self.is_processing)
        self.mi_split_tracks.set_sensitive(can_split and not self.is_processing)
        self.mi_play.set_sensitive(
            (preview_ready or has_media) and not self.is_processing
        )
        self.mi_pause_stop.set_sensitive(
            (preview_ready or bool(self.external_player_proc))
            and not self.is_processing
        )
