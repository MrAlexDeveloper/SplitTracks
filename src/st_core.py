import hashlib
import os
import re
import subprocess
from gi.repository import GLib

SUPPORTED_MEDIA_EXTS = {
    ".mp4",
    ".m4a",
    ".mp3",
    ".wav",
    ".flac",
    ".ogg",
    ".opus",
    ".aac",
    ".wma",
    ".webm",
    ".mkv",
}

VIDEO_EXTS = {".mp4", ".mkv", ".webm"}


def is_supported_media(filename):
    ext = os.path.splitext(filename)[1].lower()
    return ext in SUPPORTED_MEDIA_EXTS


def is_video_media(filename):
    ext = os.path.splitext(filename)[1].lower()
    return ext in VIDEO_EXTS


def get_media_thumbnail_path(media_path):
    """
    Извлекает миниатюру для видео (кадр на 3-й секунде или на 0-й для коротких роликов)
    или встроенную обложку альбома для аудиофайлов в кэш ~/.cache/splittracks/thumbs/.
    Возвращает путь к PNG или None.
    """
    if not os.path.isfile(media_path):
        return None

    try:
        st = os.stat(media_path)
        key = f"v2:{os.path.abspath(media_path)}:{st.st_mtime_ns}:{st.st_size}".encode(
            "utf-8"
        )
        digest = hashlib.md5(key).hexdigest()

        cache_dir = os.path.join(GLib.get_user_cache_dir(), "splittracks", "thumbs")
        os.makedirs(cache_dir, exist_ok=True)
        thumb_path = os.path.join(cache_dir, f"{digest}.png")

        if os.path.isfile(thumb_path):
            return thumb_path

        if is_video_media(media_path):
            for seek_ts in ("00:00:03", "00:00:00"):
                cmd = [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-ss",
                    seek_ts,
                    "-i",
                    media_path,
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=256:144:force_original_aspect_ratio=decrease",
                    thumb_path,
                ]
                res = subprocess.run(
                    cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8
                )
                if (
                    res.returncode == 0
                    and os.path.isfile(thumb_path)
                    and os.path.getsize(thumb_path) > 0
                ):
                    return thumb_path
        else:
            # Для аудиофайлов пробуем извлечь встроенную обложку (attached_pic)
            cmd = [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                media_path,
                "-an",
                "-vcodec",
                "png",
                "-frames:v",
                "1",
                "-vf",
                "scale=144:144:force_original_aspect_ratio=decrease",
                thumb_path,
            ]
            res = subprocess.run(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=6
            )
            if (
                res.returncode == 0
                and os.path.isfile(thumb_path)
                and os.path.getsize(thumb_path) > 0
            ):
                return thumb_path
    except Exception:
        pass

    return None


def to_seconds(t_str):
    parts = [int(p) for p in t_str.strip().split(":")]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    elif len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return 0


def format_hhmmss(sec):
    sec = max(0, int(sec))
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def sanitize_ascii(text):
    """Strip non-ASCII characters (emojis, etc.) for car head-unit compatibility."""
    return text.encode("ascii", "ignore").decode("ascii").strip()


def sanitize_filename(text):
    """Sanitize file/directory name for FAT32/exFAT compatibility."""
    cleaned = re.sub(r'[\\/:*?"<>|]', "", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def parse_filename_tags(raw_stem):
    """Extract (Default Artist, Album) from media filename stem."""
    clean = re.sub(r"\[[^\]]+\]", "", raw_stem)
    clean = sanitize_ascii(clean)

    artist = "Melodic Techno Mix"
    album = clean

    m_style = re.search(r"[Ii]n\s+(.+?)\s+[Ss]tyle", clean)
    m_by = re.search(r"[Bb]y\s+([^|-]+)", clean)

    if m_style:
        artist = f"{m_style.group(1).strip()} (Style)"
    elif m_by:
        artist = m_by.group(1).strip()
    elif " - " in clean:
        artist = clean.split(" - ", 1)[0].strip()

    if "|" in clean:
        album = clean.split("|")[-1].strip()
    elif " - " in clean:
        album = clean.split(" - ", 1)[1].strip()

    return artist, album


def get_media_duration(media_path):
    """Возвращает длительность файла в секундах (int) или None при ошибке."""
    try:
        res = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                media_path,
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        return int(float(res.stdout.strip()))
    except Exception:
        return None


def parse_tracks_file(tracks_path, default_artist, default_album=""):
    """Parse .tracks file. Returns (tracks_list, artist, album)."""
    result = []
    saved_artist = default_artist
    saved_album = default_album
    lines = []

    with open(tracks_path, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("#"):
                meta = line[1:].strip()
                if meta.lower().startswith("artist:"):
                    val = meta.split(":", 1)[1].strip()
                    if val:
                        saved_artist = val
                elif meta.lower().startswith("album:"):
                    val = meta.split(":", 1)[1].strip()
                    if val:
                        saved_album = val
                continue
            lines.append(line)

    # Skip first line if it specifies the source media filename
    if lines and is_supported_media(lines[0]):
        lines = lines[1:]

    for line in lines:
        parts = line.split(maxsplit=2)
        if len(parts) < 3:
            continue
        start, end, rest = parts
        rest_clean = sanitize_ascii(rest)
        if " - " in rest_clean:
            t_artist, t_title = rest_clean.split(" - ", 1)
        else:
            t_artist, t_title = saved_artist, rest_clean
        result.append((start, end, t_artist.strip(), t_title.strip()))

    return result, saved_artist, saved_album


def generate_tracks_from_text(raw_text, media_path):
    """
    Парсит текст описания YouTube и записывает <media_name>.tracks.
    Возвращает кортеж (track_count, duration_detected).
    """
    time_pattern = re.compile(
        r"(?:^|\s|\[|\()((?:\d{1,2}:)?\d{1,2}:\d{2})(?:\]|\))?\s*[-–—|:.]?\s*(.+)"
    )
    found = []
    for line in raw_text.splitlines():
        m = time_pattern.search(line.strip())
        if m:
            raw_t, title = m.group(1), m.group(2).strip()
            title = re.sub(r"^\d{1,2}[.)]\s*", "", title)
            if title:
                found.append((to_seconds(raw_t), title))

    if not found:
        return 0, True

    total_dur = get_media_duration(media_path)
    duration_ok = total_dur is not None and total_dur > found[-1][0]
    if not duration_ok:
        total_dur = found[-1][0] + 300

    stem = os.path.splitext(media_path)[0]
    target_file = f"{stem}.tracks"
    def_artist, def_album = parse_filename_tags(os.path.basename(stem))

    with open(target_file, "w", encoding="utf-8") as out:
        out.write(f"{os.path.basename(media_path)}\n")
        out.write(f"# artist: {def_artist}\n")
        out.write(f"# album: {def_album}\n\n")
        for i, (start_s, title) in enumerate(found):
            end_s = found[i + 1][0] if i + 1 < len(found) else total_dur
            out.write(f"{format_hhmmss(start_s)} {format_hhmmss(end_s)} {title}\n")

    return len(found), duration_ok

def extract_single_track(
    media_path,
    out_dir,
    track_num,
    total_tracks,
    start,
    end,
    artist,
    album,
    title,
    fade_in,
    fade_out,
):
    dur = to_seconds(end) - to_seconds(start)
    if dur <= 0:
        return False, f"Invalid duration for track #{track_num}: {start} -> {end}"

    fade_out_start = max(0, dur - fade_out)

    safe_artist = sanitize_filename(artist)
    safe_title = sanitize_filename(title)
    raw_fname = (
        f"{track_num:02d}. {safe_artist} - {safe_title}"
        if safe_artist
        else f"{track_num:02d}. {safe_title}"
    )
    safe_fname = sanitize_filename(raw_fname)

    af_chain = (
        f"afade=t=in:st=0:d={fade_in},afade=t=out:st={fade_out_start}:d={fade_out}"
    )

    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-ss",
        start,
        "-to",
        end,
        "-i",
        media_path,
        "-vn",
        "-af",
        af_chain,
        "-c:a",
        "libmp3lame",
        "-q:a",
        "0",
        "-id3v2_version",
        "3",
        "-metadata",
        f"artist={artist}",
        "-metadata",
        f"album={album}",
        "-metadata",
        f"title={title}",
        "-metadata",
        f"track={track_num}/{total_tracks}",
        os.path.join(out_dir, f"{safe_fname}.mp3"),
    ]

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode == 0:
            return True, ""
        err_msg = res.stderr.strip() or f"ffmpeg exited with code {res.returncode}"
        return False, err_msg
    except FileNotFoundError:
        return False, "ffmpeg binary not found"
    except OSError as e:
        return False, str(e)


import datetime
import glob
import shutil


def backup_tracks_file_once(
    tracks_path: str, backed_up_set: set, max_backups: int = 5
) -> None:
    """Создаёт .bak копию .tracks файла один раз за сессию и оставляет не более max_backups копий."""
    if not tracks_path or not os.path.isfile(tracks_path):
        return
    abs_path = os.path.abspath(tracks_path)
    if abs_path in backed_up_set:
        return

    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bak_path = f"{tracks_path}.{stamp}.bak"
    try:
        shutil.copy2(tracks_path, bak_path)
        backed_up_set.add(abs_path)
    except OSError:
        return

    # Удаляем самые старые .bak файлы для этого треклиста, оставляя не более max_backups
    pattern = f"{glob.escape(tracks_path)}.*.bak"
    backups = sorted(glob.glob(pattern))
    if len(backups) > max_backups:
        for old_bak in backups[:-max_backups]:
            try:
                os.unlink(old_bak)
            except OSError:
                pass

def save_tracks_file(
    tracks_path: str,
    media_path: str,
    default_artist: str,
    tracks: list,
    album: str = "",
) -> None:
    """Сохраняет список треков и теги Artist/Album в .tracks файл."""
    if not tracks_path:
        return
    media_name = os.path.basename(media_path) if media_path else ""
    art_header = (default_artist or "").strip()
    alb_header = (album or "").strip()

    lines = []
    if media_name:
        lines.append(f"{media_name}\n")
    if art_header:
        lines.append(f"# artist: {art_header}\n")
    if alb_header:
        lines.append(f"# album: {alb_header}\n")
    lines.append("\n")

    for start, end, artist, title in tracks:
        art = (artist or "").strip()
        tit = (title or "").strip()
        if art and art != art_header:
            lines.append(f"{start} {end} {art} - {tit}\n")
        else:
            lines.append(f"{start} {end} {tit}\n")

    with open(tracks_path, "w", encoding="utf-8") as f:
        f.writelines(lines)

