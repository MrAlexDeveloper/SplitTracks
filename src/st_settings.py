import os
import sys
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


class SettingsMenuButton(Gtk.MenuButton):
    def __init__(self, config, on_thumb_size_changed_cb, on_restart_requested_cb):
        super().__init__()
        self.config = config
        self.on_thumb_size_changed_cb = on_thumb_size_changed_cb
        self.on_restart_requested_cb = on_restart_requested_cb

        self.set_relief(Gtk.ReliefStyle.NORMAL)
        self.set_tooltip_text(_("Settings (Alt+P)"))

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        icon = Gtk.Image.new_from_icon_name(
            "emblem-system-symbolic", Gtk.IconSize.BUTTON
        )
        lbl = Gtk.Label.new_with_mnemonic(_("_Settings"))
        box.pack_start(icon, False, False, 0)
        box.pack_start(lbl, False, False, 0)
        self.add(box)

        self._build_menu()

    def _build_menu(self):
        menu = Gtk.Menu()

        # 1. Подменю размера миниатюр медиафайлов
        size_item = Gtk.MenuItem(label=_("Media Icon Size"))
        size_sub = Gtk.Menu()
        group_size = None

        for size_id, title in THUMB_MENU_ITEMS:
            r_item = Gtk.RadioMenuItem.new_with_label(group_size, title)
            if group_size is None:
                group_size = r_item.get_group()
            r_item.set_active(self.config.thumb_size == size_id)
            r_item.connect("toggled", self._on_size_toggled, size_id)
            size_sub.append(r_item)

        size_item.set_submenu(size_sub)
        menu.append(size_item)

        # 2. Подменю выбора языка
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
            r_item.set_active(self.config.language == lang_code)
            r_item.connect("toggled", self._on_lang_toggled, lang_code)
            lang_sub.append(r_item)

        lang_item.set_submenu(lang_sub)
        menu.append(lang_item)

        menu.show_all()
        self.set_popup(menu)

    def _on_size_toggled(self, radio_item, size_id):
        if not radio_item.get_active():
            return
        if self.config.thumb_size == size_id:
            return
        self.config.thumb_size = size_id
        self.config.save()
        if callable(self.on_thumb_size_changed_cb):
            self.on_thumb_size_changed_cb()

    def _on_lang_toggled(self, radio_item, lang_code):
        if not radio_item.get_active():
            return
        if self.config.language == lang_code:
            return
        self.config.language = lang_code
        self.config.save()
        if callable(self.on_restart_requested_cb):
            self.on_restart_requested_cb()
