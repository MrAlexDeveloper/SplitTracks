#!/usr/bin/env python3
import argparse
import datetime
import glob
import os
import shutil
import stat
import subprocess
import sys

DOMAIN = "splittracks"
SRC_DIR = "src"
LOCALE_DIR = os.path.join(SRC_DIR, "locale")
DESKTOP_FILE = os.path.join(SRC_DIR, f"{DOMAIN}.desktop")
BUILD_MARKER = "BUILD_DATE"
VERSION_FILE = "VERSION"


def get_version() -> str:
    if os.path.isfile(VERSION_FILE):
        with open(VERSION_FILE, "r", encoding="utf-8") as f:
            ver = f.read().strip()
            if ver:
                return ver
    return "1.0.0"


def cmd_build_date() -> None:
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch and epoch.isdigit():
        dt = datetime.datetime.fromtimestamp(int(epoch), tz=datetime.timezone.utc)
    else:
        dt = datetime.datetime.now(datetime.timezone.utc)
    stamp = dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    with open(BUILD_MARKER, "w", encoding="utf-8") as f:
        f.write(f"{stamp}\n")
    print(f"[BUILD_DATE] {stamp}")


def cmd_all() -> None:
    cmd_build_date()
    i18n_script = os.path.join("scripts", "set_i18n.py")
    if os.path.isfile(i18n_script):
        subprocess.run([sys.executable, i18n_script], check=True)


def install_file(src: str, dst: str, mode: int = 0o644) -> None:
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    os.chmod(dst, mode)


def cmd_install(prefix: str = "/usr", destdir: str = "") -> None:
    if os.name == "nt":
        print("[ERROR] System 'install' target is intended for Linux/Unix.")
        sys.exit(1)

    cmd_all()

    root = os.path.abspath(destdir) if destdir else ""
    rel_prefix = prefix.lstrip("/")

    app_dir = os.path.join(root, rel_prefix, "share", DOMAIN) if root else os.path.join(prefix, "share", DOMAIN)
    bin_dir = os.path.join(root, rel_prefix, "bin") if root else os.path.join(prefix, "bin")
    desktop_dir = os.path.join(root, rel_prefix, "share", "applications") if root else os.path.join(prefix, "share", "applications")
    locale_sys = os.path.join(root, rel_prefix, "share", "locale") if root else os.path.join(prefix, "share", "locale")

    os.makedirs(app_dir, exist_ok=True)
    os.makedirs(bin_dir, exist_ok=True)

    # 1. Static .desktop file (patch Exec path if custom prefix is used)
    dst_desktop = os.path.join(desktop_dir, f"{DOMAIN}.desktop")
    install_file(DESKTOP_FILE, dst_desktop, 0o644)
    if prefix != "/usr":
        with open(dst_desktop, "r", encoding="utf-8") as f:
            txt = f.read().replace("Exec=/usr/bin/splittracks", f"Exec={prefix}/bin/splittracks")
        with open(dst_desktop, "w", encoding="utf-8") as f:
            f.write(txt)

    # 2. Python modules
    main_py = os.path.join(SRC_DIR, f"{DOMAIN}.py")
    install_file(main_py, os.path.join(app_dir, f"{DOMAIN}.py"), 0o755)

    for py_file in sorted(glob.glob(os.path.join(SRC_DIR, "*.py"))):
        if os.path.abspath(py_file) == os.path.abspath(main_py):
            continue
        install_file(py_file, os.path.join(app_dir, os.path.basename(py_file)), 0o644)

    # 3. Metadata markers
    if os.path.isfile(VERSION_FILE):
        install_file(VERSION_FILE, os.path.join(app_dir, VERSION_FILE), 0o644)
    if os.path.isfile(BUILD_MARKER):
        install_file(BUILD_MARKER, os.path.join(app_dir, BUILD_MARKER), 0o644)

    # 4. Symlink in bin/
    bin_link = os.path.join(bin_dir, DOMAIN)
    if os.path.lexists(bin_link):
        os.unlink(bin_link)
    os.symlink(os.path.join(prefix, "share", DOMAIN, f"{DOMAIN}.py"), bin_link)

    # 5. Compiled .mo locales
    for mo_file in sorted(glob.glob(os.path.join(LOCALE_DIR, "*", "LC_MESSAGES", f"{DOMAIN}.mo"))):
        lang = os.path.basename(os.path.dirname(os.path.dirname(mo_file)))
        dst_mo = os.path.join(locale_sys, lang, "LC_MESSAGES", f"{DOMAIN}.mo")
        install_file(mo_file, dst_mo, 0o644)
        print(f"[MO] Installed {dst_mo}")

    print("[OK] Installation complete.")


def cmd_uninstall(prefix: str = "/usr", destdir: str = "") -> None:
    if os.name == "nt":
        print("[ERROR] System 'uninstall' target is intended for Linux/Unix.")
        sys.exit(1)

    root = os.path.abspath(destdir) if destdir else ""
    rel_prefix = prefix.lstrip("/")

    app_dir = os.path.join(root, rel_prefix, "share", DOMAIN) if root else os.path.join(prefix, "share", DOMAIN)
    bin_link = os.path.join(root, rel_prefix, "bin", DOMAIN) if root else os.path.join(prefix, "bin", DOMAIN)
    dst_desktop = os.path.join(root, rel_prefix, "share", "applications", f"{DOMAIN}.desktop") if root else os.path.join(prefix, "share", "applications", f"{DOMAIN}.desktop")
    locale_sys = os.path.join(root, rel_prefix, "share", "locale") if root else os.path.join(prefix, "share", "locale")

    for p in (bin_link, dst_desktop):
        if os.path.lexists(p):
            os.unlink(p)

    if os.path.isdir(app_dir) and app_dir != "/":
        shutil.rmtree(app_dir)

    for mo_path in glob.glob(os.path.join(locale_sys, "*", "LC_MESSAGES", f"{DOMAIN}.mo")):
        os.unlink(mo_path)

    print("[OK] Uninstallation complete.")


def cmd_deb() -> None:
    if not shutil.which("dpkg-deb"):
        print("[ERROR] 'dpkg-deb' not found. Run this command on Debian/Ubuntu/Mint.")
        sys.exit(1)

    version = get_version()
    pkg_name = f"{DOMAIN}_{version}_all"
    build_root = "build_deb"
    pkg_dir = os.path.join(build_root, pkg_name)
    debian_dir = os.path.join(pkg_dir, "DEBIAN")

    if os.path.exists(build_root):
        shutil.rmtree(build_root)
    os.makedirs(debian_dir, exist_ok=True)

    cmd_install(prefix="/usr", destdir=pkg_dir)

    control_content = (
        f"Package: {DOMAIN}\n"
        f"Version: {version}\n"
        "Section: sound\n"
        "Priority: optional\n"
        "Architecture: all\n"
        "Depends: python3, python3-gi, gir1.2-gtk-3.0, ffmpeg\n"
        "Maintainer: MrAlexDeveloper <https://github.com>\n"
        "Description: Split audio and video mixes into tagged MP3 tracks\n"
        " A lightweight GTK3 / XFCE desktop utility for splitting long audio\n"
        " and video mixes into individual MP3 tracks with ID3 tags.\n"
    )
    with open(os.path.join(debian_dir, "control"), "w", encoding="utf-8") as f:
        f.write(control_content)

    deb_out = f"{pkg_name}.deb"
    if os.path.exists(deb_out):
        os.unlink(deb_out)

    subprocess.run(["dpkg-deb", "--build", "--root-owner-group", pkg_dir, deb_out], check=True)
    shutil.rmtree(build_root)
    print(f"[OK] Built {deb_out}")


def cmd_clean() -> None:
    if os.path.exists("build_deb"):
        shutil.rmtree("build_deb")
    for pattern in (
        os.path.join(LOCALE_DIR, "*.pot"),
        os.path.join(LOCALE_DIR, "*", "LC_MESSAGES", "*.mo"),
        f"{DOMAIN}_*_all.deb",
    ):
        for p in glob.glob(pattern):
            os.unlink(p)
    print("[OK] Cleaned build artifacts.")


def main() -> None:
    parser = argparse.ArgumentParser(description="SplitTracks cross-platform build script")
    parser.add_argument(
        "target",
        nargs="?",
        default="all",
        choices=["all", "build-date", "install", "uninstall", "deb", "clean"],
        help="Build target (default: all)",
    )
    parser.add_argument("--prefix", default="/usr", help="Installation prefix (default: /usr)")
    parser.add_argument("--destdir", default="", help="Staging directory for packaging")
    args = parser.parse_args()

    if args.target == "all":
        cmd_all()
    elif args.target == "build-date":
        cmd_build_date()
    elif args.target == "install":
        cmd_install(prefix=args.prefix, destdir=args.destdir)
    elif args.target == "uninstall":
        cmd_uninstall(prefix=args.prefix, destdir=args.destdir)
    elif args.target == "deb":
        cmd_deb()
    elif args.target == "clean":
        cmd_clean()


if __name__ == "__main__":
    main()
