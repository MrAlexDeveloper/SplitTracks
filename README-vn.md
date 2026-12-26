# SplitTracks

Ứng dụng máy tính để bàn GTK3 / XFCE nhẹ, nguyên bản giúp tách các bản phối âm thanh và video dài (DJ set trên YouTube, buổi biểu diễn trực tiếp, podcast) thành các tệp MP3 riêng lẻ với đầy đủ thẻ ID3 chuẩn xác.

> **Các phiên bản ngôn ngữ:** [English](README.md) · [Русский](README-ru.md) · [Tiếng Việt](README-vn.md) · [简体中文](README-zh_CN.md)

![SplitTracks Screenshot](SplitTracks.png)

---

## Tính năng nổi bật

* **Thanh địa chỉ kiểu Thunar & Điều hướng nhanh**:
  * Nhập hoặc dán trực tiếp đường dẫn thư mục vào thanh địa chỉ phía trên và nhấn `Enter` (hoặc `Esc` để hủy), hoặc duyệt qua nút **Chọn thư mục** (`Alt+O` / `Ctrl+O`).
  * Làm mới danh sách tệp bất cứ lúc nào bằng phím `F5` (`Alt+R` / `Ctrl+R`).
* **Hình thu nhỏ đa phương tiện thông minh**:
  * Tự động trích xuất và lưu bộ nhớ đệm ảnh thu nhỏ từ khung hình video (tại giây thứ 3, tự động lùi về đầu đối với video ngắn) và ảnh bìa album nhúng trong tệp âm thanh.
  * Tùy chỉnh kích thước biểu tượng qua **Cài đặt → Kích thước biểu tượng đa phương tiện**: `Nhỏ`, `Bình thường`, `Lớn`, `Rất lớn`.
* **Trình phân tích danh sách bài hát từ khay nhớ tạm**:
  * Sao chép danh sách bài hát kèm mốc thời gian từ phần mô tả YouTube và nhấn **Tạo .tracks mới từ khay nhớ tạm** (`Alt+N`) để tự động tạo tệp `<tên_tệp>.tracks` với thời gian kết thúc chính xác được xác định qua `ffprobe`.
* **Tách hàng loạt & Tách đơn lẻ**:
  * Đánh dấu chọn nhiều tệp đa phương tiện đã sẵn sàng (`OK`) bằng hộp kiểm ở cột đầu tiên (hoặc chọn/bỏ chọn tất cả qua hộp kiểm trên tiêu đề) và nhấn **Tách mục đã chọn** (`Alt+S`) để xử lý hàng loạt cùng lúc.
  * Tự động kiểm tra trước tất cả các thư mục đầu ra và cảnh báo nếu thư mục đã tồn tại.
* **Xuất tệp MP3 chất lượng cao & Tương thích đầu phát ô tô**:
  * Tạo thư mục đầu ra trùng khớp chính xác với tên tệp nguồn (`<tên_tệp>/`) và xuất các tệp MP3 chất lượng VBR V0 (`-q:a 0`) theo định dạng `01. Artist - Track Title.mp3`.
  * Ghi thẻ ID3v2.3 sạch sẽ (`artist`, `album`, `title`, `track`) và áp dụng hiệu ứng **Rõ dần (Fade In)** và **Mờ dần (Fade Out)** mượt mà.
* **Trình phát nghe thử tích hợp & Menu ngữ cảnh**:
  * Nhấp đúp hoặc nhấn `Enter` vào bất kỳ bài hát nào trong danh sách để phát toàn bộ đoạn bài hát đó qua `ffplay` với bộ đếm thời gian thực `MM:SS / MM:SS` và nút **Dừng nghe thử** (`Esc`). Quá trình phát nhạc vẫn tiếp tục liền mạch ngay cả khi đang chạy tách tệp ở chế độ nền.
  * Nhấp đúp hoặc nhấn `Enter` vào tệp đa phương tiện ở danh sách bên trái để mở bằng trình phát mặc định của hệ thống mà không bị chồng chéo âm thanh.
  * Nhấp chuột phải vào tệp đa phương tiện để mở thư mục chứa tệp trong trình quản lý tệp (**Mở vị trí tệp**).
* **Thao tác hoàn toàn bằng bàn phím**:
  * Chuyển đổi tiêu điểm giữa danh sách tệp và danh sách bài hát bằng `Tab` / `Shift+Tab` (danh sách không hoạt động vẫn giữ đường viền mờ quanh hàng đang chọn), nhảy nhanh đến các trường thẻ ID3 (`Alt+T`, `Alt+L`, `Alt+I`, `Alt+U`) và quay lại danh sách bằng `Esc`.
* **Hỗ trợ đa ngôn ngữ (8 ngôn ngữ + Giao diện RTL)**:
  * Chuyển đổi ngôn ngữ tức thì qua **Cài đặt → Ngôn ngữ (Language)** (`Alt+P`): Tiếng Anh, Tiếng Nga, Tiếng Ả Rập (hỗ trợ đầy đủ bố cục từ phải sang trái), Tiếng Đan Mạch, Tiếng Đức, Tiếng Tây Ban Nha, Tiếng Ý, Tiếng Việt và Tiếng Trung Giản thể.

---

## Định dạng tệp `.tracks`

SplitTracks tìm kiếm tệp `<tên_tệp>.tracks` nằm cùng thư mục với tệp đa phương tiện gốc (hoặc tự tạo từ khay nhớ tạm).

```text
# Dòng đầu tiên tùy chọn: tên tệp đa phương tiện gốc
00:00:00 00:05:12 Tên bài hát
00:05:12 00:10:45 Nghệ sĩ - Tên bài hát
```

* Các dòng bắt đầu bằng `#` và dòng trống sẽ được bỏ qua.
* Các định dạng đa phương tiện được hỗ trợ: `.mp4`, `.m4a`, `.mp3`, `.wav`, `.flac`, `.ogg`, `.opus`, `.aac`, `.wma`, `.webm`, `.mkv`.

---

## Yêu cầu hệ thống

* **Python 3** cùng thư viện **PyGObject / GTK3** (`python3-gi`, `gir1.2-gtk-3.0`)
* Bộ công cụ **FFmpeg** (`ffmpeg`, `ffprobe`, `ffplay`) — nếu chưa cài đặt trên Debian/Ubuntu/Mint, SplitTracks sẽ đề xuất cài đặt chỉ với một cú nhấp chuột khi khởi động.
* **GNU gettext** (để biên dịch các gói ngôn ngữ từ mã nguồn)

### Cài đặt các gói phụ thuộc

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

## Biên dịch & Cài đặt

```bash
# Biên dịch bản dịch và tệp .desktop
make

# Cài đặt toàn hệ thống (mặc định PREFIX=/usr)
sudo make install
```

Gỡ cài đặt khỏi hệ thống:
```bash
sudo make uninstall
```

---

## Phím tắt

| Phím tắt | Chức năng |
| :--- | :--- |
| `Alt+O` / `Ctrl+O` | Chọn thư mục làm việc |
| `F5` / `Alt+R` / `Ctrl+R` | Làm mới danh sách tệp |
| `Alt+P` | Mở menu Cài đặt (kích thước biểu tượng & ngôn ngữ) |
| `Alt+N` | Tạo tệp `.tracks` từ khay nhớ tạm |
| `Alt+C` | Xóa tệp `.tracks` của tệp đang chọn |
| `Alt+S` | Bắt đầu tách bài hát (hàng loạt đã chọn hoặc tệp hiện tại) |
| `Tab` / `Shift+Tab` | Chuyển tiêu điểm giữa danh sách tệp và danh sách bài hát |
| `Enter` / Nhấp đúp | Mở tệp bằng trình phát mặc định (trái) hoặc phát bài hát qua `ffplay` (phải) |
| `Alt+T` / `Alt+L` | Chuyển đến trường nhập Nghệ sĩ / Album |
| `Alt+I` / `Alt+U` | Chuyển đến trường Rõ dần / Mờ dần |
| `Esc` | Đưa tiêu điểm từ ô nhập liệu về danh sách hoặc dừng phát nghe thử |
| `Alt+A` | Mở hộp thoại Giới thiệu |
| `Ctrl+Q` / `Ctrl+W` | Thoát ứng dụng |

---

## Giấy phép

MIT License.
