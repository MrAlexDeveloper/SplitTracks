# st_deps.py

import shlex
import shutil
import subprocess
import sys

INSTALL_HINTS = (
    "• Debian / Ubuntu / Mint:\n"
    "  sudo apt update && sudo apt install -y ffmpeg python3-gi gir1.2-gtk-3.0\n\n"
    "• Fedora / RHEL:\n"
    "  sudo dnf install -y ffmpeg python3-gobject gtk3\n\n"
    "• Arch / Manjaro:\n"
    "  sudo pacman -S --needed ffmpeg python-gobject gtk3\n\n"
    "• openSUSE:\n"
    "  sudo zypper install -y ffmpeg python3-gobject gtk3"
)


def _show_fallback_gui_error(title, message):
    """Показывает графическое окно ошибки при запуске через .desktop без установленного PyGObject."""
    full_text = f"{title}\n\n{message}"

    if shutil.which("zenity"):
        subprocess.run(
            [
                "zenity",
                "--error",
                "--width=520",
                f"--title={title}",
                f"--text={message}",
            ],
            check=False,
        )
        return

    if shutil.which("yad"):
        subprocess.run(
            ["yad", "--error", "--width=520", f"--title={title}", f"--text={message}"],
            check=False,
        )
        return

    if shutil.which("kdialog"):
        subprocess.run(["kdialog", "--title", title, "--error", message], check=False)
        return

    if shutil.which("xmessage"):
        subprocess.run(["xmessage", "-center", full_text], check=False)
        return

    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(title, message)
        root.destroy()
    except Exception:
        pass


def check_core_gi_deps():
    """Проверяет базовые GTK3/GI зависимости до создания окна."""
    missing = []
    try:
        import gi

        gi.require_version("Gdk", "3.0")
        gi.require_version("GdkPixbuf", "2.0")
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, GdkPixbuf, GLib, Gtk  # noqa: F401
    except Exception as e:
        missing.append(str(e))

    if missing:
        details = "; ".join(missing)
        sys.stderr.write(
            "[splittracks] Missing required system GTK3 / PyGObject libraries:\n"
            f"  Details: {details}\n\n"
            "Install the required packages for your distribution:\n"
            f"{INSTALL_HINTS}\n"
        )
        _show_fallback_gui_error(
            "SplitTracks — Missing System Packages",
            f"Required GTK3 / PyGObject libraries were not found:\n{details}\n\n"
            f"Please install the required packages:\n\n{INSTALL_HINTS}",
        )
        sys.exit(1)


def get_missing_ffmpeg_tools():
    """Возвращает список отсутствующих утилит из пакета ffmpeg."""
    return [
        tool for tool in ("ffmpeg", "ffprobe", "ffplay") if shutil.which(tool) is None
    ]


def _is_apt_package_available(pkg_name="ffmpeg"):
    if not shutil.which("apt-cache"):
        return False
    try:
        res = subprocess.run(
            ["apt-cache", "show", pkg_name],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        return res.returncode == 0
    except Exception:
        return False


def _detect_terminal():
    for candidate in (
        "xfce4-terminal",
        "gnome-terminal",
        "x-terminal-emulator",
        "xterm",
    ):
        if shutil.which(candidate):
            return candidate
    return None


def prompt_install_ffmpeg(parent, dialog_builder, tr):
    """
    Проверяет наличие ffmpeg/ffprobe/ffplay.
    При наличии apt предлагает установку в терминале, иначе — инструкцию для ручной установки.
    """
    missing = get_missing_ffmpeg_tools()
    if not missing:
        return True

    from gi.repository import Gtk

    missing_str = ", ".join(missing)
    can_apt = _is_apt_package_available("ffmpeg")
    term = _detect_terminal()

    if can_apt and term:
        dlg = dialog_builder(
            parent=parent,
            win_title=tr("Missing Dependencies"),
            primary_text=tr("Package 'ffmpeg' is required"),
            secondary_text=tr(
                "The following required utilities were not found: {tools}.\n\n"
                "Do you want to install the 'ffmpeg' package now?"
            ).format(tools=missing_str),
            icon_name="system-software-install",
            buttons=[
                (tr("_Later"), Gtk.ResponseType.CANCEL, None),
                (tr("_Install"), Gtk.ResponseType.YES, "suggested-action"),
            ],
            default_response=Gtk.ResponseType.YES,
        )
        resp = dlg.run()
        dlg.destroy()

        if resp == Gtk.ResponseType.YES:
            msg_ok = tr("Installation complete. You can close this terminal.")
            msg_err = tr("Installation failed! You can close this terminal.")
            apt_cmd = (
                "if sudo apt update && sudo apt install -y ffmpeg; then "
                f"printf '\\n----------------------------------------\\n%s\\n' {shlex.quote(msg_ok)}; "
                "else "
                f"printf '\\n----------------------------------------\\n%s\\n' {shlex.quote(msg_err)}; "
                "fi"
            )
            sh_cmd = f"sh -c {shlex.quote(apt_cmd)}"
            if "xfce4-terminal" in term:
                cmd = [term, "--hold", "-e", sh_cmd]
            elif "gnome-terminal" in term:
                cmd = [term, "--", "sh", "-c", f"{apt_cmd}; exec bash"]
            else:
                cmd = [term, "-e", sh_cmd]

            try:
                subprocess.Popen(cmd, start_new_session=True)
            except OSError as e:
                err_dlg = dialog_builder(
                    parent=parent,
                    win_title=tr("Error"),
                    primary_text=tr("Failed to launch terminal"),
                    secondary_text=str(e),
                    icon_name="dialog-error",
                )
                err_dlg.run()
                err_dlg.destroy()
        return False

    dlg = dialog_builder(
        parent=parent,
        win_title=tr("Missing Dependencies"),
        primary_text=tr("Package 'ffmpeg' is not installed"),
        secondary_text=tr(
            "Missing utilities: {tools}.\n\n"
            "Please install 'ffmpeg' manually using your package manager:\n\n{hints}"
        ).format(tools=missing_str, hints=INSTALL_HINTS),
        icon_name="dialog-warning",
        buttons=[(tr("_OK"), Gtk.ResponseType.OK, "suggested-action")],
        default_response=Gtk.ResponseType.OK,
    )
    dlg.run()
    dlg.destroy()
    return False
