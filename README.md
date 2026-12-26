# SplitTracks

A lightweight, native GTK3 / XFCE desktop application for splitting long audio and video mixes (YouTube DJ sets, live sessions, podcasts) into individual, properly tagged MP3 tracks.

> **Language versions:** [English](README.md) · [Русский](README-ru.md) · [Tiếng Việt](README-vn.md) · [简体中文](README-zh_CN.md)

![SplitTracks Screenshot](SplitTracks.png)


---

## Features

* **Thunar-Style Location Bar & Quick Navigation**:
  * Type or paste a folder path directly into the top address bar and press `Enter` (or `Esc` to cancel), or browse via **Select Folder** (`Alt+O` / `Ctrl+O`).
  * Refresh the directory contents anytime with `F5` (`Alt+R` / `Ctrl+R`).
* **Smart Media Thumbnails**:
  * Automatically extracts and caches video frame thumbnails (from the 3rd second, with fallback to the beginning for short clips) and embedded album covers for audio files.
  * Configurable thumbnail sizes via **Settings → Media Icon Size**: `Small`, `Normal`, `Large`, `Huge`.
* **Clipboard Tracklist Parser**:
  * Copy a tracklist with timestamps from a YouTube description and click **New .tracks from Clipboard** (`Alt+N`) to automatically generate a `<media_name>.tracks` file with accurate end timestamps detected via `ffprobe`.
* **Batch & Single Splitting**:
  * Check multiple ready (`OK`) media files using the first column checkboxes (or toggle all via the header checkbox) and click **Split Selected** (`Alt+S`) to process an entire batch at once.
  * Checks all target output directories beforehand and warns before overwriting existing folders.
* **Clean MP3 Export & Car Head-Unit Compatibility**:
  * Creates output directories matching the source media filename (`<media_name>/`) and exports VBR V0 (`-q:a 0`) MP3 files named `01. Artist - Track Title.mp3`.
  * Writes clean ID3v2.3 tags (`artist`, `album`, `title`, `track`) and applies smooth configurable **Fade In** and **Fade Out** transitions.
* **Built-in Track Playback & Context Menu**:
  * Double-click or press `Enter` on any track in the tracklist to play the full track segment via `ffplay` with a live `MM:SS / MM:SS` progress timer and **Stop Preview** (`Esc`) button. Playback continues uninterrupted even while batch extraction runs in the background.
  * Double-click or press `Enter` on a media file in the left list to launch it in your default system media player without audio overlap.
  * Right-click any media file to open its location in your file manager (**Open File Location**).
* **Full Keyboard Workflow**:
  * Switch between the file list and tracklist with `Tab` / `Shift+Tab` (inactive list preserves a subtle row outline), jump directly to ID3 fields (`Alt+T`, `Alt+L`, `Alt+I`, `Alt+U`), and return to lists with `Esc`.
* **Multi-Language Support (8 Locales + RTL)**:
  * Switch languages on the fly via **Settings → Language** (`Alt+P`): English, Russian, Arabic (with full Right-to-Left layout), Danish, German, Spanish, Italian, Vietnamese, and Simplified Chinese.

---

## `.tracks` File Format

SplitTracks looks for a `<media_name>.tracks` file next to the source media file (or generates it from your clipboard).

```text
# Optional first line: source media filename
00:00:00 00:05:12 Track Title
00:05:12 00:10:45 Artist - Track Title
```

* Lines starting with `#` and empty lines are ignored.
* Supported media extensions: `.mp4`, `.m4a`, `.mp3`, `.wav`, `.flac`, `.ogg`, `.opus`, `.aac`, `.wma`, `.webm`, `.mkv`.

---

## Requirements

* **Python 3** with **PyGObject / GTK3** (`python3-gi`, `gir1.2-gtk-3.0`)
* **FFmpeg** suite (`ffmpeg`, `ffprobe`, `ffplay`) — if missing on Debian/Ubuntu/Mint, SplitTracks will offer one-click installation on startup.
* **GNU gettext** (for building translations from source)

### Installing Dependencies

* **Debian / Ubuntu / Linux Mint:**
  ```bash
  sudo apt update
  sudo apt install -y ffmpeg python3-gi gir1.2-gtk-3.0 gettext
  sudo apt install -y translate-shell
  ```
* **Fedora / RHEL:**
  ```bash
  sudo dnf install -y ffmpeg python3-gobject gtk3 gettext translate-shell
  ```
* **Arch / Manjaro:**
  ```bash
  sudo pacman -S --needed ffmpeg python-gobject gtk3 gettext translate-shell
  ```

---

## Build & Installation

```bash
# Compile translations and desktop entry
make

# Install system-wide (default PREFIX=/usr)
sudo make install
```

To uninstall:
```bash
sudo make uninstall
```

---

## Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Alt+O` / `Ctrl+O` | Select working folder |
| `F5` / `Alt+R` / `Ctrl+R` | Refresh file list |
| `Alt+P` | Open Settings menu (icon size & language) |
| `Alt+N` | Create `.tracks` file from clipboard |
| `Alt+C` | Delete `.tracks` file for selected media |
| `Alt+S` | Start splitting (selected batch or active file) |
| `Tab` / `Shift+Tab` | Switch focus between media list and tracklist |
| `Enter` / Double-click | Play media in default player (left) or play track via `ffplay` (right) |
| `Alt+T` / `Alt+L` | Focus Artist / Album ID3 input |
| `Alt+I` / `Alt+U` | Focus Fade In / Fade Out spinbutton |
| `Esc` | Return focus from inputs to lists, or stop active track preview |
| `Alt+A` | Open About dialog |
| `Ctrl+Q` / `Ctrl+W` | Exit application |

---

## License

MIT License.
