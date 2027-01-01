# st_i18n.py

import gettext
import json
import locale
import os
from gi.repository import GLib

APP_DOMAIN = "splittracks"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOCAL_LOCALE_DIR = os.path.join(BASE_DIR, "locale")
SYS_LOCALE_DIR = "/usr/share/locale"

LOCALE_DIR = LOCAL_LOCALE_DIR if os.path.isdir(LOCAL_LOCALE_DIR) else SYS_LOCALE_DIR

SUPPORTED_LANGUAGES = [
    ("system", "System Default"),
    ("en", "English"),
    ("ru", "Русский (Russian)"),
    ("da", "Dansk (Danish)"),
    ("de", "Deutsch (German)"),
    ("es", "Español (Spanish)"),
    ("it", "Italiano (Italian)"),
    ("zh_CN", "简体中文 (Chinese)"),
    ("ar", "العربية (Arabic)"),
    ("vi", "Tiếng Việt (Vietnamese)"),
]


def _read_saved_language():
    cfg_file = os.path.join(GLib.get_user_config_dir(), "splittracks", "config.json")
    try:
        if os.path.isfile(cfg_file):
            with open(cfg_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    lang = data.get("language")
                    if isinstance(lang, str) and lang:
                        return lang
    except Exception:
        pass
    return "system"


try:
    locale.setlocale(locale.LC_ALL, "")
except locale.Error:
    pass

_selected_lang = _read_saved_language()
if _selected_lang == "en":
    os.environ["LANGUAGE"] = "en"
    _translation = gettext.NullTranslations()
elif _selected_lang != "system":
    os.environ["LANGUAGE"] = _selected_lang
    _translation = gettext.translation(
        APP_DOMAIN, localedir=LOCALE_DIR, languages=[_selected_lang], fallback=True
    )
else:
    _translation = gettext.translation(APP_DOMAIN, localedir=LOCALE_DIR, fallback=True)

_ = _translation.gettext


def get_available_languages():
    """Возвращает список доступных в системе/проекте языков из SUPPORTED_LANGUAGES."""
    result = []
    for code, title in SUPPORTED_LANGUAGES:
        if code in ("system", "en"):
            result.append((code, title))
            continue
        mo_path = os.path.join(LOCALE_DIR, code, "LC_MESSAGES", f"{APP_DOMAIN}.mo")
        po_path = os.path.join(LOCALE_DIR, code, "LC_MESSAGES", f"{APP_DOMAIN}.po")
        if os.path.isfile(mo_path) or os.path.isfile(po_path):
            result.append((code, title))
    return result


def _read_marker_file(filename, fallback):
    for candidate in (
        os.path.join(BASE_DIR, filename),
        os.path.join(os.path.dirname(BASE_DIR), filename),
    ):
        try:
            with open(candidate, "r", encoding="utf-8") as f:
                val = f.read().strip()
                if val:
                    return val
        except OSError:
            pass
    return fallback


APP_VERSION = _read_marker_file("VERSION", "1.0.0")
APP_BUILD_DATE = _read_marker_file("BUILD_DATE", "dev")


def apply_gtk_text_direction(gtk_module):
    """Устанавливает направление интерфейса справа налево для арабского и слева направо для остальных."""
    lang = _selected_lang
    if lang == "system":
        sys_lang = (
            os.environ.get("LANGUAGE")
            or os.environ.get("LC_ALL")
            or os.environ.get("LANG")
            or ""
        )
        is_rtl = sys_lang.lower().startswith("ar")
    else:
        is_rtl = lang.lower().startswith("ar")

    gtk_module.Widget.set_default_direction(
        gtk_module.TextDirection.RTL if is_rtl else gtk_module.TextDirection.LTR
    )
