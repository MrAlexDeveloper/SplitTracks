# SplitTracks

A lightweight, native GTK3 / XFCE desktop application for splitting long audio and video mixes (YouTube DJ sets, live sessions, podcasts) into individual, properly tagged audio tracks.

> **Language versions:** [English](README.md) · [Русский](README-ru.md) · [Tiếng Việt](README-vn.md) · [简体中文](README-zh_CN.md)

![SplitTracks Screenshot](SplitTracks.png)

---

## Features

* **Classic GTK3 Menu Bar (`File`, `Tracks`, `Help`)**:
  * **File**: Open working folder (`Ctrl+O`), configure **Settings** (`Ctrl+Alt+S`), or exit (`Ctrl+Q`).
  * **Tracks**: Generate `.tracks` from clipboard, remove tracklist, select **Output Format** and **Embed Cover Art**, control playback (**Play**, **Pause / Stop**, **Volume**), toggle track boundary editing (`F2`), and start splitting (`Alt+S`).
  * **Help**: Open the built-in step-by-step **User Guide** (`F1`) or view **About**.
* **Thunar-Style Location Bar & Quick Navigation**:
  * Type or paste a folder path directly into the top address bar and press `Enter` (or `Esc` to cancel), or browse via **Select Folder** (`Ctrl+O`).
  * Refresh the directory contents anytime with the **Reload** button or `F5` (`Ctrl+R`).
* **Source & Target Status Bars**:
  * Displays source media duration, container, video resolution/codec, and audio stream properties (`ffprobe`) directly below the file list.
  * Displays the active target encoding format, cover art embedding status, and fade durations right above the track editor.
* **Multiple Output Formats & Cover Art Embedding**:
  * Choose from 5 encoding presets via **Tracks → Output Format**: `MP3 VBR V0 (~245 kbps)`, `MP3 CBR 320 kbps`, `AAC / M4A (256 kbps)`, `FLAC (Lossless)`, and `WAV (PCM 16-bit)`.
  * Optionally embed source album covers or extracted video thumbnails directly into exported MP3, M4A, and FLAC tracks (**Tracks → Embed Cover Art**).
* **Smart Media Thumbnails**:
  * Automatically extracts and caches video frame thumbnails (from the 3rd second, with fallback to the beginning for short clips) and embedded album covers for audio files.
  * Configurable thumbnail sizes via **File → Settings → Media Icon Size**: `Small`, `Normal`, `Large`, `Huge`.
* **Clipboard Tracklist Parser**:
  * Copy a tracklist with timestamps from a YouTube description and select **Tracks → New .tracks from Clipboard** to automatically generate a `<media_name>.tracks` file with accurate end timestamps detected via `ffprobe`.
* **Interactive Track Boundary Editor**:
  * Toggle **Edit** (`F2` or **Tracks → Activate tracks time editing**) to fine-tune track `Start` and `End` timestamps manually or capture the current playback position on the fly with `[` and `]`. Automatically creates session backups (`.bak`).
* **Batch & Single Splitting**:
  * Mark multiple ready (`OK`) media files in the left list using `Space` or the first-column checkboxes (or toggle all via the header checkbox) and click **Split Selected [N]** (`Alt+S`) to process an entire batch at once.
  * Checks all target output directories beforehand and warns before overwriting existing folders.
* **Built-in Track Playback, System Master Volume & Context Menu**:
  * Double-click or press `Enter` on any track in the tracklist to play the full track segment via `ffplay` with a live `MM:SS / MM:SS [HH:MM:SS]` progress timer, high-contrast seek bar, and **Pause / Stop** (`Space` / `Esc`). Playback continues uninterrupted even while batch extraction runs in the background.
  * Control OS master volume directly with `+` / `-` (or mouse wheel over the volume indicator) and toggle **Mute** with `M`.
  * Double-click or press `Enter` on a media file in the left list to launch it in your default system media player without audio overlap.
  * Right-click any media file or track to play it or open its location in your file manager (**Open File Location**).
* **Light & Dark Theme Support**:
  * Toggle **File → Settings → Dark Theme** (`Ctrl+Alt+S`) on the fly without restarting the application.
* **Multi-Language Support (8 Locales + RTL)**:
  * Switch languages on the fly via **File → Settings → Language** (`Ctrl+Alt+S`): English, Russian, Arabic (with full Right-to-Left layout), Danish, German, Spanish, Italian, Vietnamese, and Simplified Chinese.

---

## Step-by-Step User Guide

1. **Prepare a Tracklist**:
   * Select a working folder via **File → Open folder** (`Ctrl+O`) or paste a path into the top address bar.
   * Copy a tracklist with timestamps from a video description and run **Tracks → New .tracks from Clipboard**.
   * Ready media files are marked with `OK` in the left list.
2. **Edit Track Boundaries (`F2`)**:
   * Select a track in the right list and press `Enter` (or double-click) to start playback.
   * Press `F2` (or click **Edit**) to enable track boundary editing.
   * Seek to the exact track start using `Left` / `Right` arrows (`±5s`) or the seek bar, then press `[` to capture the **Start** time.
   * Seek to the track end and press `]` to capture the **End** time.
   * You can also fine-tune **Start** / **End** manually using the `-` / `+` buttons or typing `HH:MM:SS`.
   * Every change is saved automatically to the `.tracks` file (a `.bak` backup is created once per session).
3. **Configure Tags, Format & Split (`Alt+S`)**:
   * Fill in **Artist**, **Album**, and **Fade In / Fade Out** durations (saved automatically).
   * Choose the target codec via **Tracks → Output Format** (`MP3 V0`, `MP3 320k`, `AAC`, `FLAC`, or `WAV`) and toggle **Embed Cover Art**.
   * For batch processing, mark multiple `OK` files in the left list using `Space` or checkboxes.
   * Press `Alt+S` (or click **Split Tracks**) and choose the destination folder.

---

## `.tracks` File Format

SplitTracks looks for a `<media_name>.tracks` file next to the source media file (or generates it from your clipboard).

```text
# Optional first line: source media filename
# artist: Default Artist
# album: Album Title
00:00:00 00:05:12 Track Title
00:05:12 00:10:45 Artist - Track Title
```

* Lines starting with `#` (except `# artist:` and `# album:` metadata) and empty lines are ignored.
* Supported media extensions: `.mp4`, `.m4a`, `.mp3`, `.wav`, `.flac`, `.ogg`, `.opus`, `.aac`, `.wma`, `.webm`, `.mkv`.

---

## Requirements

* **Python 3** with **PyGObject / GTK3** (`python3-gi`, `gir1.2-gtk-3.0`)
* **FFmpeg** suite (`ffmpeg`, `ffprobe`, `ffplay`) — if missing on Debian/Ubuntu/Mint, SplitTracks will offer one-click installation on startup.
* **GNU gettext** (optional, for building translations from source)

### Installing Dependencies

* **Debian / Ubuntu / Linux Mint:**
  ```bash
  sudo apt update
  sudo apt install -y ffmpeg python3-gi gir1.2-gtk-3.0 gettext
  ```
* **Fedora / RHEL:**
  ```bash
  sudo dnf install -y ffmpeg python3-gobject gtk3 gettext
  ```
* **Arch / Manjaro:**
  ```bash
  sudo pacman -S --needed ffmpeg python-gobject gtk3 gettext
  ```

---

## Build & Installation

```bash
# Compile translations and build timestamp
python3 build.py

# Install system-wide (default PREFIX=/usr)
sudo python3 build.py install
```

To uninstall:
```bash
sudo python3 build.py uninstall
```

---

## Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Ctrl+O` | Select working folder (**File → Open folder**) |
| `F5` / `Ctrl+R` | Reload file list |
| `Ctrl+Alt+S` | Open **File → Settings** menu (language, icon size & dark theme) |
| `F2` | Toggle track boundary editing (**Tracks → Activate tracks time editing**) |
| `[` / `]` | Set current playback position as track `Start` / `End` (in Edit mode) |
| `Alt+S` | Start splitting (**Tracks → Split Tracks**) |
| `Tab` / `Shift+Tab` | Switch focus between media list, tracklist, and ID3 fields |
| `Enter` / Double-click | Open media in system player (left) or play track via `ffplay` (right) |
| `Space` | Toggle batch selection (left) or Play / Pause track preview (right) |
| `Left` / `Right` | Seek backward / forward by 5 seconds during track preview |
| `+` / `-` / `M` | Adjust system master volume (`±5%`) and toggle Mute |
| `Esc` | Stop preview and reset to track start, or return focus to lists |
| `F1` | Open built-in **User Guide** (**Help → User Guide**) |
| `Ctrl+Q` / `Ctrl+W` | Exit application (**File → Exit**) |

---

## License

MIT License.
