# st_dialogs.py

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from st_i18n import APP_BUILD_DATE, APP_VERSION, _


def translate_keyval_to_latin(event):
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


def build_modern_dialog(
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


def show_about_dialog(parent):
    about = Gtk.AboutDialog(transient_for=parent, modal=True)
    about.set_program_name("SplitTracks")
    about.set_version(f"{APP_VERSION} ({_('Built:')} {APP_BUILD_DATE})")
    about.set_comments(_("Split media mixes into tagged MP3 tracks"))
    about.set_website("https://github.com")
    about.set_website_label("GitHub Repository")
    about.set_authors(["MrAlexDeveloper\navl.mail.post@gmail.com"])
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
    lbl_fmt_title.set_markup(f"<b>{GLib.markup_escape_text(_('Format example:'))}</b>")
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
        key = translate_keyval_to_latin(event)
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
