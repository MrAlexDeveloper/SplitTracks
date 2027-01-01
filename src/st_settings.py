# st_settings.py

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from st_i18n import _, get_available_languages

THUMB_MENU_ITEMS = [
    ("small", _("Small")),
    ("normal", _("Normal")),
    ("large", _("Large")),
    ("huge", _("Huge")),
]


def apply_gtk_theme(dark: bool) -> None:
    """Enable or disable GTK dark theme preference on the fly."""
    settings = Gtk.Settings.get_default()
    if settings is not None:
        settings.set_property("gtk-application-prefer-dark-theme", bool(dark))


def build_settings_submenu(
    config, on_thumb_size_changed_cb, on_restart_requested_cb
) -> Gtk.Menu:
    """Build the Settings submenu (Language, Media Icon Size, Dark Theme)."""
    menu = Gtk.Menu()

    # 1. Language submenu
    lang_label = _("Language")
    if lang_label != "Language":
        lang_label = f"{lang_label} (Language)"
    lang_item = Gtk.MenuItem(label=lang_label)
    lang_sub = Gtk.Menu()
    group_lang = None

    for lang_code, lang_title in get_available_languages():
        display_title = _("System Default") if lang_code == "system" else lang_title
        r_item = Gtk.RadioMenuItem.new_with_label(group_lang, display_title)
        if group_lang is None:
            group_lang = r_item.get_group()
        r_item.set_active(config.language == lang_code)
        r_item.connect(
            "toggled",
            _on_lang_toggled,
            config,
            lang_code,
            on_restart_requested_cb,
        )
        lang_sub.append(r_item)

    lang_item.set_submenu(lang_sub)
    menu.append(lang_item)

    # 2. Media Icon Size submenu
    size_item = Gtk.MenuItem(label=_("Media Icon Size"))
    size_sub = Gtk.Menu()
    group_size = None

    for size_id, title in THUMB_MENU_ITEMS:
        r_item = Gtk.RadioMenuItem.new_with_label(group_size, title)
        if group_size is None:
            group_size = r_item.get_group()
        r_item.set_active(config.thumb_size == size_id)
        r_item.connect(
            "toggled",
            _on_size_toggled,
            config,
            size_id,
            on_thumb_size_changed_cb,
        )
        size_sub.append(r_item)

    size_item.set_submenu(size_sub)
    menu.append(size_item)

    menu.append(Gtk.SeparatorMenuItem())

    # 3. Dark Theme toggle
    dark_item = Gtk.CheckMenuItem.new_with_mnemonic(_("_Dark Theme"))
    dark_item.set_active(getattr(config, "dark_theme", False))
    dark_item.connect("toggled", _on_dark_theme_toggled, config)
    menu.append(dark_item)

    menu.show_all()
    return menu


def _on_size_toggled(radio_item, config, size_id, callback):
    if not radio_item.get_active() or config.thumb_size == size_id:
        return
    config.thumb_size = size_id
    config.save()
    if callable(callback):
        callback()


def _on_lang_toggled(radio_item, config, lang_code, callback):
    if not radio_item.get_active() or config.language == lang_code:
        return
    config.language = lang_code
    config.save()
    if callable(callback):
        callback()


def _on_dark_theme_toggled(check_item, config):
    is_dark = check_item.get_active()
    config.dark_theme = is_dark
    config.save()
    apply_gtk_theme(is_dark)
