# st_panes.py

import gi

gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import GdkPixbuf, GLib, Gtk

from st_formats import get_output_format_spec
from st_i18n import _
from st_right_pane import RightPaneBuilderMixin


class PanesBuilderMixin(RightPaneBuilderMixin):
    """Построение левой и правой панелей главного окна и статусных строк."""

    @staticmethod
    def _make_status_label() -> Gtk.Label:
        lbl = Gtk.Label(xalign=0)
        lbl.set_ellipsize(3)  # Pango.EllipsizeMode.END
        lbl.set_single_line_mode(True)
        lbl.set_has_tooltip(True)
        lbl.connect("query-tooltip", PanesBuilderMixin._on_status_label_tooltip)
        return lbl

    @staticmethod
    def _on_status_label_tooltip(widget, _x, _y, _kb, tooltip):
        text = widget.get_text()
        if not text:
            return False
        layout = widget.get_layout()
        if layout and layout.is_ellipsized():
            tooltip.set_text(text)
            return True
        return False

    def _update_output_status_bar(self):
        if not hasattr(self, "lbl_output_status"):
            return
        spec = get_output_format_spec(self.config.output_format)
        parts = [f"{_('Target format:')} {spec['short_label']}"]
        if spec["supports_cover"] and self.config.embed_cover:
            parts.append(_("Cover Art"))
        if hasattr(self, "spin_fade_in") and hasattr(self, "spin_fade_out"):
            fi = int(self.spin_fade_in.get_value())
            fo = int(self.spin_fade_out.get_value())
            parts.append(f"Fade {fi}s/{fo}s")
        self.lbl_output_status.set_text(" • ".join(parts))

    def _set_source_status_text(self, text: str):
        if hasattr(self, "lbl_source_status"):
            self.lbl_source_status.set_text(text)

    def _build_left_pane(self) -> Gtk.Box:
        left_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        left_vbox.set_margin_end(6)

        files_header_hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        left_vbox.pack_start(files_header_hbox, False, False, 0)

        btn_refresh = Gtk.Button()
        btn_refresh.set_image(
            Gtk.Image.new_from_icon_name("view-refresh-symbolic", Gtk.IconSize.BUTTON)
        )
        btn_refresh.set_relief(Gtk.ReliefStyle.NONE)
        btn_refresh.set_tooltip_text(_("Reload directory (F5)"))
        btn_refresh.connect(
            "clicked",
            lambda _b: self.load_directory(
                self.config.work_dir, preserve_selection=True
            ),
        )
        files_header_hbox.pack_start(btn_refresh, False, False, 0)

        lbl_files = Gtk.Label(xalign=0)
        lbl_files.set_markup(
            f"<b>{GLib.markup_escape_text(_('Files in Directory'))}</b>"
        )
        files_header_hbox.pack_start(lbl_files, True, True, 0)

        self.files_store = Gtk.ListStore(
            bool, bool, str, str, str, str, GdkPixbuf.Pixbuf
        )
        self.files_tree = Gtk.TreeView(model=self.files_store)
        self.files_tree.set_enable_search(False)
        self.files_tree.set_activate_on_single_click(False)
        self.files_tree.get_style_context().add_class("dim-inactive")
        self.files_tree.set_has_tooltip(True)
        self.files_tree.connect("query-tooltip", self._on_files_tree_query_tooltip)
        self.files_tree.connect("row-activated", self.on_media_preview)
        self.files_tree.connect("focus-in-event", self._on_files_tree_focus_in)
        self.files_tree.connect("button-press-event", self._on_files_tree_button_press)
        self.files_tree.connect("popup-menu", self._on_files_tree_popup_menu)
        self.files_tree.connect("key-press-event", self._on_tree_volume_and_edit_key_press)

        toggle_renderer = Gtk.CellRendererToggle()
        toggle_renderer.connect("toggled", self._on_file_check_toggled)
        col_check = Gtk.TreeViewColumn(
            "", toggle_renderer, active=0, activatable=1, visible=1
        )
        col_check.set_resizable(False)
        col_check.set_clickable(True)
        self.header_check = Gtk.CheckButton()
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

        source_status_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        source_status_box.set_size_request(-1, 30)
        self.lbl_source_status = self._make_status_label()
        self.lbl_source_status.set_text(_("No media selected"))
        source_status_box.pack_start(self.lbl_source_status, True, True, 0)
        left_vbox.pack_start(source_status_box, False, False, 0)

        return left_vbox
