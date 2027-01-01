# st_guide.py

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from st_i18n import _


def show_user_guide_dialog(parent):
    """Display a clean, scrollable step-by-step User Guide dialog."""
    dlg = Gtk.Dialog(
        title=_("SplitTracks — User Guide"),
        transient_for=parent,
        modal=True,
    )

    config = getattr(parent, "config", None)
    if (
        config is not None
        and getattr(config, "guide_width", None)
        and getattr(config, "guide_height", None)
    ):
        init_w = max(480, int(config.guide_width))
        init_h = max(380, int(config.guide_height))
    elif parent is not None:
        pw, ph = parent.get_size()
        init_w = max(520, int(pw * 0.75))
        init_h = max(420, int(ph * 0.75))
    else:
        init_w, init_h = 740, 480

    dlg.set_default_size(init_w, init_h)
    dlg.set_size_request(480, 360)
    dlg.set_resizable(True)
    dlg.set_position(
        Gtk.WindowPosition.CENTER_ON_PARENT if parent else Gtk.WindowPosition.CENTER
    )
    dlg.set_icon_name("help-browser")

    content = dlg.get_content_area()
    content.set_border_width(12)
    content.set_spacing(10)

    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroll.set_shadow_type(Gtk.ShadowType.IN)
    content.pack_start(scroll, True, True, 0)

    body_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    body_box.set_border_width(16)
    scroll.add(body_box)

    sections = [
        (
            _("1. Overview & Preparing a Tracklist"),
            _(
                "SplitTracks splits long audio and video mixes into individual tagged audio tracks.\n"
                "• Select a working folder via File → Open folder (Ctrl+O) or paste a path into the top bar.\n"
                "• Copy a tracklist with timestamps from a video description and run Tracks → New .tracks from Clipboard.\n"
                "• Ready media files are marked with 'OK' in the left list."
            ),
        ),
        (
            _("2. Step-by-Step Track Boundary Editing"),
            _(
                "• Select a track in the right list and press Enter (or double-click) to start playback.\n"
                "• Press F2 (or click Edit) to enable track boundary editing.\n"
                "• Seek to the exact track start using Left / Right arrows (±5s) or the seek bar, then press '[' to capture the Start time.\n"
                "• Seek to the track end and press ']' to capture the End time.\n"
                "• You can also fine-tune Start / End manually using the '-' / '+' buttons or typing HH:MM:SS.\n"
                "• Every change is saved automatically to the .tracks file (a .bak backup is created once per session)."
            ),
        ),
        (
            _("3. Tags, Output Format & Splitting"),
            _(
                "• Fill in Artist, Album, and Fade In / Fade Out durations (saved automatically).\n"
                "• Choose the target codec via Tracks → Output Format (MP3 V0, MP3 320k, AAC, FLAC, or WAV) and toggle Embed Cover Art.\n"
                "• For batch processing, mark multiple 'OK' files in the left list using Space or checkboxes.\n"
                "• Press Alt+S (or click Split Tracks) and choose the destination folder."
            ),
        ),
        (
            _("4. Essential Keyboard Shortcuts"),
            _(
                "• Tab / Shift+Tab — Switch focus between file list, tracklist, and ID3 fields\n"
                "• Enter — Open media in system player (left) or play selected track (right)\n"
                "• Space — Toggle batch selection (left) or Play / Pause track preview (right)\n"
                "• Esc — Stop preview and reset to track start, or return focus to lists\n"
                "• + / - / M — Adjust system master volume (±5%) and toggle Mute\n"
                "• F2 — Toggle Edit mode   |   [ / ] — Capture Start / End timestamp\n"
                "• Ctrl+O — Open folder   |   F5 / Ctrl+R — Reload   |   Ctrl+Alt+S — Settings"
            ),
        ),
    ]

    for title, body in sections:
        sec_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

        lbl_title = Gtk.Label(xalign=0)
        lbl_title.set_line_wrap(True)
        lbl_title.set_markup(f"<b><big>{GLib.markup_escape_text(title)}</big></b>")
        sec_box.pack_start(lbl_title, False, False, 0)

        lbl_body = Gtk.Label(xalign=0)
        lbl_body.set_line_wrap(True)
        lbl_body.set_text(body)
        sec_box.pack_start(lbl_body, False, False, 0)

        body_box.pack_start(sec_box, False, False, 0)

    action_area = dlg.get_action_area()
    action_area.set_border_width(8)
    action_area.set_layout(Gtk.ButtonBoxStyle.END)
    btn_close = dlg.add_button(_("_Close"), Gtk.ResponseType.CLOSE)
    btn_close.set_use_underline(True)
    btn_close.set_size_request(96, -1)
    btn_close.get_style_context().add_class("suggested-action")
    dlg.set_default_response(Gtk.ResponseType.CLOSE)

    def _on_dialog_map(_w):
        btn_close.grab_focus()
        vadj = scroll.get_vadjustment()
        if vadj is not None:
            vadj.set_value(vadj.get_lower())
        return False

    dlg.connect("map-event", lambda w, _e: _on_dialog_map(w))
    dlg.connect(
        "key-press-event",
        lambda w, e: (
            w.response(Gtk.ResponseType.CLOSE) if e.keyval == Gdk.KEY_Escape else None
        ),
    )

    dlg.show_all()
    dlg.run()

    if config is not None:
        w, h = dlg.get_size()
        if w >= 480 and h >= 360:
            config.guide_width = w
            config.guide_height = h
            config.save()

    dlg.destroy()
