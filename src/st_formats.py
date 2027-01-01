# st_formats.py

import json
import os
import subprocess

from st_core import (
    format_hhmmss,
    get_media_thumbnail_path,
    sanitize_filename,
    to_seconds,
)
from st_i18n import _

OUTPUT_FORMATS = [
    {
        "id": "mp3_v0",
        "menu_label": "MP3 VBR V0 (~245 kbps)",
        "short_label": "MP3 VBR V0 (~245 kbps)",
        "ext": ".mp3",
        "codec_args": ["-c:a", "libmp3lame", "-q:a", "0", "-id3v2_version", "3"],
        "supports_cover": True,
    },
    {
        "id": "mp3_320",
        "menu_label": "MP3 CBR 320 kbps",
        "short_label": "MP3 CBR 320 kbps",
        "ext": ".mp3",
        "codec_args": ["-c:a", "libmp3lame", "-b:a", "320k", "-id3v2_version", "3"],
        "supports_cover": True,
    },
    {
        "id": "aac_256",
        "menu_label": "AAC / M4A (256 kbps)",
        "short_label": "AAC / M4A (256 kbps)",
        "ext": ".m4a",
        "codec_args": ["-c:a", "aac", "-b:a", "256k"],
        "supports_cover": True,
    },
    {
        "id": "flac",
        "menu_label": "FLAC (Lossless)",
        "short_label": "FLAC (Lossless)",
        "ext": ".flac",
        "codec_args": ["-c:a", "flac", "-compression_level", "5"],
        "supports_cover": True,
    },
    {
        "id": "wav",
        "menu_label": "WAV (PCM 16-bit)",
        "short_label": "WAV (PCM 16-bit)",
        "ext": ".wav",
        "codec_args": ["-c:a", "pcm_s16le"],
        "supports_cover": False,
    },
]

_FORMAT_MAP = {item["id"]: item for item in OUTPUT_FORMATS}


def get_output_format_spec(fmt_id: str) -> dict:
    return _FORMAT_MAP.get(fmt_id, OUTPUT_FORMATS[0])


def get_media_info_summary(media_path: str) -> str:
    """Возвращает компактную сводку параметров медиафайла через ffprobe для статусной строки."""
    if not media_path or not os.path.isfile(media_path):
        return ""
    try:
        res = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration:stream=codec_type,codec_name,bit_rate,sample_rate,width,height",
                "-of",
                "json",
                media_path,
            ],
            capture_output=True,
            text=True,
            timeout=6,
            check=True,
        )
        data = json.loads(res.stdout)
    except Exception:
        return _("Unknown format")

    fmt = data.get("format") or {}
    streams = data.get("streams") or []

    dur_str = ""
    if fmt.get("duration"):
        try:
            dur_str = format_hhmmss(int(float(fmt["duration"])))
        except Exception:
            pass

    ext = os.path.splitext(media_path)[1].lstrip(".").upper()
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    parts = []
    if dur_str:
        parts.append(dur_str)

    if v_stream and v_stream.get("width") and v_stream.get("height"):
        v_codec = (v_stream.get("codec_name") or "").upper()
        parts.append(f"{ext} ({v_codec} {v_stream['height']}p)" if v_codec else ext)
    elif ext:
        parts.append(ext)

    if a_stream:
        a_parts = []
        a_codec = (a_stream.get("codec_name") or "").upper()
        if a_codec:
            a_parts.append(a_codec)
        if a_stream.get("bit_rate"):
            try:
                kbps = int(round(int(a_stream["bit_rate"]) / 1000.0))
                if kbps > 0:
                    a_parts.append(f"{kbps}k")
            except Exception:
                pass
        if a_stream.get("sample_rate"):
            try:
                khz = int(a_stream["sample_rate"]) / 1000.0
                a_parts.append(f"{khz:g}kHz")
            except Exception:
                pass
        if a_parts:
            parts.append(" ".join(a_parts))

    return " • ".join(parts)


def extract_track_formatted(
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
    fmt_id="mp3_v0",
    embed_cover=True,
):
    """Извлекает трек в выбранный формат с тегами и опциональной обложкой."""
    dur = to_seconds(end) - to_seconds(start)
    if dur <= 0:
        return False, f"Invalid duration for track #{track_num}: {start} -> {end}"

    spec = get_output_format_spec(fmt_id)
    fade_out_start = max(0, dur - fade_out)

    safe_artist = sanitize_filename(artist)
    safe_title = sanitize_filename(title)
    raw_fname = (
        f"{track_num:02d}. {safe_artist} - {safe_title}"
        if safe_artist
        else f"{track_num:02d}. {safe_title}"
    )
    safe_fname = sanitize_filename(raw_fname)
    out_file = os.path.join(out_dir, f"{safe_fname}{spec['ext']}")

    af_chain = (
        f"afade=t=in:st=0:d={fade_in},afade=t=out:st={fade_out_start}:d={fade_out}"
    )

    cover_path = (
        get_media_thumbnail_path(media_path)
        if (embed_cover and spec["supports_cover"])
        else None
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
    ]
    if cover_path:
        cmd.extend(
            [
                "-i",
                cover_path,
                "-map",
                "0:a",
                "-map",
                "1:v",
                "-c:v",
                "copy",
                "-disposition:v:0",
                "attached_pic",
            ]
        )
    else:
        cmd.append("-vn")

    cmd.extend(["-af", af_chain])
    cmd.extend(spec["codec_args"])
    cmd.extend(
        [
            "-metadata",
            f"artist={artist}",
            "-metadata",
            f"album={album}",
            "-metadata",
            f"title={title}",
            "-metadata",
            f"track={track_num}/{total_tracks}",
            out_file,
        ]
    )

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode == 0:
            return True, ""
        return False, res.stderr.strip() or f"ffmpeg exited with code {res.returncode}"
    except FileNotFoundError:
        return False, "ffmpeg binary not found"
    except OSError as e:
        return False, str(e)
