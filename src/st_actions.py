# st_actions.py

import os
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk

from st_core import generate_tracks_from_text
from st_dialogs import build_modern_dialog
from st_i18n import _


class ActionsMixin:
    """Действия над папками, треклистами, ID3-тегами и диалогами подтверждения."""

    def _on_thumb_size_changed(self):
        if self.config.work_dir and os.path.isdir(self.config.work_dir):
            self.load_directory(self.config.work_dir, preserve_selection=True)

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

    def _on_work_dir_entry_activate(self, entry):
        path = os.path.expanduser(entry.get_text().strip())
        if path and os.path.isdir(path):
            self.config.work_dir = path
            self.config.save()
            self.load_directory(path, preserve_selection=False)
            self._focus_files_tree()
        else:
            entry.set_text(self.config.work_dir or "")

    def _on_tags_entry_committed(self, _entry, _event=None):
        if not self.current_tracks_file or not os.path.isfile(self.current_tracks_file):
            return False

        old_default = getattr(self, "_loaded_default_artist", "")
        new_artist = self.entry_artist.get_text().strip()

        for i, row in enumerate(self.tracks_store):
            st, en, tr_art, tit = self.parsed_tracks[i]
            if not tr_art or tr_art == old_default:
                row[3] = new_artist
                self.parsed_tracks[i] = (st, en, new_artist, tit)

        self._loaded_default_artist = new_artist
        self._commit_tracks_edit(-1)
        return False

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
                    "A tracklist file already exists for:\n\n'{name}'\n\n"
                    "Do you want to overwrite it with clipboard data?"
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
                "You are about to delete the tracklist file:\n\n'{file}'\n\n"
                "The source media file will NOT be touched.\n\nContinue?"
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
        dlg = build_modern_dialog(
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
        dlg = build_modern_dialog(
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
