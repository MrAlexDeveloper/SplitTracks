# st_right_pane.py

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from st_i18n import _


class RightPaneBuilderMixin:
    """Построение правой панели (поля тегов, таблица треков, статус вывода и панель Edit)."""

    def _on_fade_changed(self, _spin):
        self.config.fade_in = int(self.spin_fade_in.get_value())
        self.config.fade_out = int(self.spin_fade_out.get_value())
        self.config.save()
        self._update_output_status_bar()

    def _build_right_pane(self) -> Gtk.Box:
        right_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        right_vbox.set_margin_start(10)

        lbl_right = Gtk.Label(xalign=0)
        lbl_right.set_markup(
            f"<b>{GLib.markup_escape_text(_('Tracklist & ID3 Tags'))}</b>"
        )
        right_vbox.pack_start(lbl_right, False, False, 0)

        tags_grid = Gtk.Grid(column_spacing=8, row_spacing=6)
        right_vbox.pack_start(tags_grid, False, False, 0)

        lbl_artist = Gtk.Label.new_with_mnemonic(_("Ar_tist:"))
        lbl_artist.set_xalign(0)
        self.entry_artist = Gtk.Entry(hexpand=True)
        self.entry_artist.connect("key-press-event", self._on_id3_widget_key_press)
        self.entry_artist.connect("focus-out-event", self._on_entry_focus_out)
        self.entry_artist.connect("activate", self._on_tags_entry_committed)
        self.entry_artist.connect("focus-out-event", self._on_tags_entry_committed)
        lbl_artist.set_mnemonic_widget(self.entry_artist)
        tags_grid.attach(lbl_artist, 0, 0, 1, 1)
        tags_grid.attach(self.entry_artist, 1, 0, 1, 1)

        lbl_album = Gtk.Label.new_with_mnemonic(_("A_lbum:"))
        lbl_album.set_xalign(0)
        self.entry_album = Gtk.Entry(hexpand=True)
        self.entry_album.connect("key-press-event", self._on_id3_widget_key_press)
        self.entry_album.connect("focus-out-event", self._on_entry_focus_out)
        self.entry_album.connect("activate", self._on_tags_entry_committed)
        self.entry_album.connect("focus-out-event", self._on_tags_entry_committed)
        lbl_album.set_mnemonic_widget(self.entry_album)
        tags_grid.attach(lbl_album, 0, 1, 1, 1)
        tags_grid.attach(self.entry_album, 1, 1, 1, 1)

        fade_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl_fade_in = Gtk.Label.new_with_mnemonic(_("Fade _In (sec):"))
        fade_box.pack_start(lbl_fade_in, False, False, 0)
        self.spin_fade_in = Gtk.SpinButton.new_with_range(0, 30, 1)
        self.spin_fade_in.set_value(self.config.fade_in)
        self.spin_fade_in.connect("key-press-event", self._on_id3_widget_key_press)
        self.spin_fade_in.connect("focus-out-event", self._on_entry_focus_out)
        self.spin_fade_in.connect("value-changed", self._on_fade_changed)
        lbl_fade_in.set_mnemonic_widget(self.spin_fade_in)
        fade_box.pack_start(self.spin_fade_in, False, False, 0)

        lbl_fade_out = Gtk.Label.new_with_mnemonic(_("Fade O_ut (sec):"))
        fade_box.pack_start(lbl_fade_out, False, False, 0)
        self.spin_fade_out = Gtk.SpinButton.new_with_range(0, 30, 1)
        self.spin_fade_out.set_value(self.config.fade_out)
        self.spin_fade_out.connect("key-press-event", self._on_id3_widget_key_press)
        self.spin_fade_out.connect("focus-out-event", self._on_entry_focus_out)
        self.spin_fade_out.connect("value-changed", self._on_fade_changed)
        lbl_fade_out.set_mnemonic_widget(self.spin_fade_out)
        fade_box.pack_start(self.spin_fade_out, False, False, 0)
        tags_grid.attach(fade_box, 1, 2, 1, 1)

        self.tracks_store = Gtk.ListStore(str, str, str, str, str)
        self.tracks_tree = Gtk.TreeView(model=self.tracks_store)
        self.tracks_tree.set_enable_search(False)
        self.tracks_tree.set_activate_on_single_click(False)
        self.tracks_tree.get_style_context().add_class("dim-inactive")
        self.tracks_tree.set_has_tooltip(True)
        self.tracks_tree.connect("query-tooltip", self._on_tracks_tree_query_tooltip)
        self.tracks_tree.connect("row-activated", self.on_track_preview)
        self.tracks_tree.connect("focus-in-event", self._on_tracks_tree_focus_in)
        self.tracks_tree.connect(
            "button-press-event", self._on_tracks_tree_button_press
        )
        self.tracks_tree.connect("popup-menu", self._on_tracks_tree_popup_menu)
        self.tracks_tree.connect("key-press-event", self._on_tree_volume_and_edit_key_press)
        self.tracks_tree.get_selection().connect("changed", self._on_track_selected)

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

        self.lbl_output_status = self._make_status_label()
        self._update_output_status_bar()
        right_vbox.pack_start(self.lbl_output_status, False, False, 0)

        right_vbox.pack_start(self._build_editor_bar(), False, False, 0)

        return right_vbox
