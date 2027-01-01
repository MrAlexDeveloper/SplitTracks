# st_batch.py

import os
import threading
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from st_core import (
    parse_filename_tags,
    parse_tracks_file,
    sanitize_filename,
)
from st_deps import get_missing_ffmpeg_tools, prompt_install_ffmpeg
from st_dialogs import ProgressDialog, build_modern_dialog
from st_formats import extract_track_formatted
from st_i18n import _


class BatchExtractMixin:
    """Пакетная и одиночная нарезка треков в выбранный формат с прогресс-диалогом."""

    def _build_batch_jobs(self, chosen_root):
        checked = self._get_checked_ready_rows()
        jobs = []

        if checked:
            for row in checked:
                media_path = row[4]
                tracks_path = row[5]
                stem = os.path.splitext(os.path.basename(media_path))[0]
                if media_path == self.current_media:
                    album = self.entry_album.get_text().strip() or stem
                    tracks = list(self.parsed_tracks)
                else:
                    def_artist, def_album = parse_filename_tags(stem)
                    tracks, _saved_art, saved_alb = parse_tracks_file(
                        tracks_path, def_artist, def_album
                    )
                    album = saved_alb or stem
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
            prompt_install_ffmpeg(self, build_modern_dialog, _)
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
                    "Existing audio files inside may be overwritten.\n\nContinue?"
                ).format(paths=preview_list),
                confirm_label=_("_Continue"),
                destructive=False,
            ):
                return

        self.start_batch_extraction(chosen_root, jobs)

    def start_batch_extraction(self, chosen_root, jobs):
        self.is_processing = True
        self.btn_extract.set_sensitive(False)
        self._sync_menu_sensitivity()

        fade_in = int(self.spin_fade_in.get_value())
        fade_out = int(self.spin_fade_out.get_value())
        fmt_id = self.config.output_format
        embed_cover = self.config.embed_cover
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
                    ok, err_msg = extract_track_formatted(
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
                        fmt_id=fmt_id,
                        embed_cover=embed_cover,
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
        self._sync_menu_sensitivity()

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
