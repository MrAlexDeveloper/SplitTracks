# SplitTracks

一款轻量级原生 GTK3 / XFCE 桌面应用程序，用于将长音频和视频混音（YouTube DJ 现场、实况演出、播客等）分割为带有完整 ID3 标签的独立 MP3 音轨。

> **语言版本：** [English](README.md) · [Русский](README-ru.md) · [Tiếng Việt](README-vn.md) · [简体中文](README-zh_CN.md)

![SplitTracks Screenshot](SplitTracks.png)

---

## 主要功能

* **Thunar 风格地址栏与快速导航**：
  * 直接在顶部地址栏中输入或粘贴文件夹路径并按 `Enter` 打开（按 `Esc` 取消），或点击 **选择文件夹**（`Alt+O` / `Ctrl+O`）浏览目录。
  * 随时按 `F5`（`Alt+R` / `Ctrl+R`）刷新目录文件列表。
* **智能媒体缩略图**：
  * 自动提取并缓存视频画面帧（默认截取第 3 秒画面，短视频自动回退至开头）以及音频文件的内嵌专辑封面。
  * 可通过 **设置 → 媒体图标大小** 随时切换缩略图尺寸：`小`、`标准`、`大`、`超大`。
* **剪贴板音轨列表解析器**：
  * 从 YouTube 视频简介中复制带有时间戳的曲目列表，点击 **从剪贴板新建 .tracks**（`Alt+N`），即可自动生成 `<媒体文件名>.tracks` 文件，并通过 `ffprobe` 自动识别精确结束时间。
* **批量与单文件分割**：
  * 使用第一列复选框勾选多个就绪（`OK`）的媒体文件（或点击表头复选框一键全选/取消全选），点击 **分割所选**（`Alt+S`）即可批量处理。
  * 开始转换前自动检查所有目标输出目录，若目录已存在则提前发出覆盖警告。
* **高质量 MP3 导出与车载播放器兼容**：
  * 创建与源媒体文件名完全一致的输出目录（`<媒体文件名>/`），以最高 VBR V0 音质（`-q:a 0`）导出命名为 `01. Artist - Track Title.mp3` 的音频文件。
  * 写入纯净的 ID3v2.3 标签（`artist`、`album`、`title`、`track`），并支持自定义平滑 **淡入（Fade In）** 与 **淡出（Fade Out）** 效果。
* **内置音轨试听与右键菜单**：
  * 双击或按 `Enter` 播放右侧音轨列表中的任意曲目，通过 `ffplay` 完整播放该曲目区间，底部实时显示 `MM:SS / MM:SS` 进度计时器与 **停止试听**（`Esc`）按钮。后台运行批量分割时试听不会中断。
  * 双击或按 `Enter` 打开左侧列表中的媒体文件，自动调用系统默认播放器且避免声音重叠。
  * 右键单击任意媒体文件，可通过 **打开文件所在位置** 在文件管理器中直接定位该文件。
* **全键盘高效操作**：
  * 使用 `Tab` / `Shift+Tab` 在文件列表与音轨列表之间切换焦点（非活动列表保留清晰的选中行边框提示），使用快捷键直达 ID3 输入框（`Alt+T`、`Alt+L`、`Alt+I`、`Alt+U`），按 `Esc` 返回列表。
* **多语言界面支持（8 种语言 + RTL 从右到左布局）**：
  * 通过 **设置 → 语言 (Language)**（`Alt+P`）即时切换语言：英语、俄语、阿拉伯语（完整支持从右到左镜像布局）、丹麦语、德语、西班牙语、意大利语、越南语以及简体中文。

---

## `.tracks` 文件格式

SplitTracks 会在源媒体文件同级目录下查找 `<媒体文件名>.tracks` 文件（或通过剪贴板自动生成）。

```text
# 可选首行：源媒体文件名
00:00:00 00:05:12 曲目标题
00:05:12 00:10:45 艺术家 - 曲目标题
```

* 以 `#` 开头的注释行及空行将被自动忽略。
* 支持的媒体文件格式：`.mp4`、`.m4a`、`.mp3`、`.wav`、`.flac`、`.ogg`、`.opus`、`.aac`、`.wma`、`.webm`、`.mkv`。

---

## 系统要求

* **Python 3** 及 **PyGObject / GTK3**（`python3-gi`、`gir1.2-gtk-3.0`）
* **FFmpeg** 工具集（`ffmpeg`、`ffprobe`、`ffplay`）—— 在 Debian/Ubuntu/Mint 上若未安装，启动时将提示一键自动安装。
* **GNU gettext**（用于从源码编译多语言翻译文件）

### 安装依赖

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

## 编译与安装

```bash
# 编译翻译文件与 .desktop 桌面入口
make

# 安装到系统目录（默认 PREFIX=/usr）
sudo make install
```

卸载：
```bash
sudo make uninstall
```

---

## 快捷键一览

| 快捷键 | 功能说明 |
| :--- | :--- |
| `Alt+O` / `Ctrl+O` | 选择工作文件夹 |
| `F5` / `Alt+R` / `Ctrl+R` | 刷新文件列表 |
| `Alt+P` | 打开设置菜单（图标大小与语言） |
| `Alt+N` | 从剪贴板创建 `.tracks` 文件 |
| `Alt+C` | 删除所选媒体的 `.tracks` 文件 |
| `Alt+S` | 开始分割音轨（批量所选或当前文件） |
| `Tab` / `Shift+Tab` | 在媒体列表与音轨列表之间切换焦点 |
| `Enter` / 双击 | 使用默认播放器打开媒体（左侧）或通过 `ffplay` 试听音轨（右侧） |
| `Alt+T` / `Alt+L` | 聚焦至 艺术家 / 专辑 ID3 输入框 |
| `Alt+I` / `Alt+U` | 聚焦至 淡入 / 淡出 秒数输入框 |
| `Esc` | 从输入框返回列表，或停止当前音轨试听 |
| `Alt+A` | 打开“关于”对话框 |
| `Ctrl+Q` / `Ctrl+W` | 退出应用程序 |

---

## 开源协议

MIT License.
