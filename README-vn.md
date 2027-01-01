# SplitTracks

Ứng dụng máy tính để bàn GTK3 / XFCE nhẹ, nguyên bản giúp tách các bản phối âm thanh và video dài (DJ set trên YouTube, buổi biểu diễn trực tiếp, podcast) thành các tệp âm thanh riêng lẻ với đầy đủ thẻ ID3 chuẩn xác.

> **Các phiên bản ngôn ngữ:** [English](README.md) · [Русский](README-ru.md) · [Tiếng Việt](README-vn.md) · [简体中文](README-zh_CN.md)

![SplitTracks Screenshot](SplitTracks.png)

---

## Tính năng nổi bật

* **Thanh menu GTK3 cổ điển (`Tệp`, `Bản nhạc`, `Trợ giúp`)**:
  * **Tệp**: Mở thư mục làm việc (`Ctrl+O`), cấu hình **Cài đặt** (`Ctrl+Alt+S`) hoặc thoát ứng dụng (`Ctrl+Q`).
  * **Bản nhạc**: Tạo tệp `.tracks` từ khay nhớ tạm, xóa danh sách bài, chọn **Định dạng xuất** và **Nhúng ảnh bìa**, điều khiển phát nhạc (**Phát**, **Tạm dừng / Dừng**, **Âm lượng**), bật/tắt chỉnh sửa thời gian bài hát (`F2`) và bắt đầu tách (`Alt+S`).
  * **Trợ giúp**: Mở **Hướng dẫn sử dụng** từng bước tích hợp (`F1`) hoặc xem thông tin **Giới thiệu**.
* **Thanh địa chỉ kiểu Thunar & Điều hướng nhanh**:
  * Nhập hoặc dán trực tiếp đường dẫn thư mục vào thanh địa chỉ phía trên và nhấn `Enter` (hoặc `Esc` để hủy), hoặc duyệt qua nút **Chọn thư mục** (`Ctrl+O`).
  * Làm mới danh sách tệp bất cứ lúc nào bằng nút tải lại hoặc phím `F5` (`Ctrl+R`).
* **Thanh trạng thái nguồn & đích**:
  * Hiển thị thời lượng, định dạng tệp, độ phân giải/codec video và thông số luồng âm thanh nguồn (`ffprobe`) ngay dưới danh sách tệp bên trái.
  * Hiển thị định dạng xuất đang chọn, trạng thái nhúng ảnh bìa và thời lượng Fade In / Fade Out ngay phía trên thanh chỉnh sửa bài hát.
* **5 định dạng xuất & Nhúng ảnh bìa**:
  * Chọn từ 5 cấu hình mã hóa qua **Bản nhạc → Định dạng xuất**: `MP3 VBR V0 (~245 kbps)`, `MP3 CBR 320 kbps`, `AAC / M4A (256 kbps)`, `FLAC (Lossless)` và `WAV (PCM 16-bit)`.
  * Tùy chọn nhúng ảnh bìa album gốc hoặc khung hình thu nhỏ video trực tiếp vào các tệp MP3, M4A và FLAC đã xuất (**Bản nhạc → Nhúng ảnh bìa**).
* **Hình thu nhỏ đa phương tiện thông minh**:
  * Tự động trích xuất và lưu bộ nhớ đệm ảnh thu nhỏ từ khung hình video (tại giây thứ 3, tự động lùi về đầu đối với video ngắn) và ảnh bìa album nhúng trong tệp âm thanh.
  * Tùy chỉnh kích thước biểu tượng qua **Tệp → Cài đặt → Kích thước biểu tượng đa phương tiện**: `Nhỏ`, `Bình thường`, `Lớn`, `Rất lớn`.
* **Trình phân tích danh sách bài hát từ khay nhớ tạm**:
  * Sao chép danh sách bài hát kèm mốc thời gian từ phần mô tả YouTube và chọn **Bản nhạc → Tạo .tracks từ khay nhớ tạm** để tự động tạo tệp `<tên_tệp>.tracks` với thời gian kết thúc chính xác được xác định qua `ffprobe`.
* **Trình chỉnh sửa ranh giới bài hát trực quan**:
  * Bật nút **Chỉnh sửa** (`F2` hoặc **Bản nhạc → Kích hoạt chỉnh sửa thời gian**) để tinh chỉnh mốc thời gian `Bắt đầu` và `Kết thúc` thủ công hoặc lấy nhanh vị trí phát hiện tại bằng phím `[` và `]`. Tự động tạo bản sao lưu phiên làm việc (`.bak`).
* **Tách hàng loạt & Tách đơn lẻ**:
  * Đánh dấu chọn nhiều tệp đa phương tiện đã sẵn sàng (`OK`) bằng phím `Space` hoặc hộp kiểm ở cột đầu tiên (hoặc chọn/bỏ chọn tất cả qua hộp kiểm trên tiêu đề) và nhấn **Tách mục đã chọn [N]** (`Alt+S`) để xử lý hàng loạt cùng lúc.
  * Tự động kiểm tra trước tất cả các thư mục đầu ra và cảnh báo nếu thư mục đã tồn tại.
* **Trình phát nghe thử tích hợp, Âm lượng chính hệ thống & Menu ngữ cảnh**:
  * Nhấp đúp hoặc nhấn `Enter` vào bất kỳ bài hát nào trong danh sách để phát toàn bộ đoạn bài hát đó qua `ffplay` với bộ đếm thời gian thực `MM:SS / MM:SS [HH:MM:SS]`, thanh tua tương phản cao và điều khiển **Tạm dừng / Dừng** (`Space` / `Esc`). Quá trình phát nhạc vẫn tiếp tục liền mạch ngay cả khi đang chạy tách tệp ở chế độ nền.
  * Điều chỉnh âm lượng chính của hệ thống trực tiếp bằng phím `+` / `-` (hoặc cuộn chuột trên chỉ báo âm lượng) và bật/tắt **Tắt tiếng** bằng phím `M`.
  * Nhấp đúp hoặc nhấn `Enter` vào tệp đa phương tiện ở danh sách bên trái để mở bằng trình phát mặc định của hệ thống mà không bị chồng chéo âm thanh.
  * Nhấp chuột phải vào tệp đa phương tiện hoặc bài hát để phát hoặc mở thư mục chứa tệp trong trình quản lý tệp (**Mở vị trí tệp**).
* **Hỗ trợ giao diện Sáng & Tối**:
  * Bật/tắt **Tệp → Cài đặt → Giao diện tối** (`Ctrl+Alt+S`) ngay lập tức mà không cần khởi động lại ứng dụng.
* **Hỗ trợ đa ngôn ngữ (8 ngôn ngữ + Giao diện RTL)**:
  * Chuyển đổi ngôn ngữ tức thì qua **Tệp → Cài đặt → Ngôn ngữ (Language)** (`Ctrl+Alt+S`): Tiếng Anh, Tiếng Nga, Tiếng Ả Rập (hỗ trợ đầy đủ bố cục từ phải sang trái), Tiếng Đan Mạch, Tiếng Đức, Tiếng Tây Ban Nha, Tiếng Ý, Tiếng Việt và Tiếng Trung Giản thể.

---

## Hướng dẫn sử dụng từng bước

1. **Chuẩn bị danh sách bài hát**:
   * Chọn thư mục làm việc qua **Tệp → Mở thư mục** (`Ctrl+O`) hoặc dán đường dẫn vào thanh địa chỉ trên cùng.
   * Sao chép danh sách bài hát kèm mốc thời gian từ mô tả video và chọn **Bản nhạc → Tạo .tracks từ khay nhớ tạm**.
   * Các tệp đa phương tiện sẵn sàng sẽ được đánh dấu `OK` ở danh sách bên trái.
2. **Chỉnh sửa ranh giới bài hát (`F2`)**:
   * Chọn bài hát ở danh sách bên phải và nhấn `Enter` (hoặc nhấp đúp) để bắt đầu phát.
   * Nhấn `F2` (hoặc nhấp **Chỉnh sửa**) để bật chỉnh sửa ranh giới bài hát.
   * Tua đến đúng đầu bài bằng mũi tên `Trái` / `Phải` (`±5 giây`) hoặc thanh trượt, rồi nhấn `[` để lấy mốc **Bắt đầu**.
   * Tua đến cuối bài và nhấn `]` để lấy mốc **Kết thúc**.
   * Bạn cũng có thể chỉnh thủ công **Bắt đầu** / **Kết thúc** bằng các nút `-` / `+` hoặc nhập trực tiếp `HH:MM:SS`.
   * Mọi thay đổi được tự động lưu vào tệp `.tracks` (tạo bản sao lưu `.bak` một lần mỗi phiên).
3. **Cấu hình thẻ ID3, định dạng xuất & Tách bài (`Alt+S`)**:
   * Điền **Nghệ sĩ**, **Album** và thời lượng **Rõ dần / Mờ dần** (tự động lưu).
   * Chọn định dạng xuất qua **Bản nhạc → Định dạng xuất** (`MP3 V0`, `MP3 320k`, `AAC`, `FLAC` hoặc `WAV`) và bật/tắt **Nhúng ảnh bìa**.
   * Để tách hàng loạt, đánh dấu nhiều tệp `OK` ở danh sách bên trái bằng phím `Space` hoặc hộp kiểm.
   * Nhấn `Alt+S` (hoặc nhấp **Tách các bản nhạc**) và chọn thư mục lưu.

---

## Định dạng tệp `.tracks`

SplitTracks tìm kiếm tệp `<tên_tệp>.tracks` nằm cùng thư mục với tệp đa phương tiện gốc (hoặc tự tạo từ khay nhớ tạm).

```text
# Dòng đầu tiên tùy chọn: tên tệp đa phương tiện gốc
# artist: Nghệ sĩ mặc định
# album: Tên album
00:00:00 00:05:12 Tên bài hát
00:05:12 00:10:45 Nghệ sĩ - Tên bài hát
```

* Các dòng bắt đầu bằng `#` (ngoại trừ siêu dữ liệu `# artist:` và `# album:`) cùng dòng trống sẽ được bỏ qua.
* Các định dạng đa phương tiện được hỗ trợ: `.mp4`, `.m4a`, `.mp3`, `.wav`, `.flac`, `.ogg`, `.opus`, `.aac`, `.wma`, `.webm`, `.mkv`.

---

## Yêu cầu hệ thống

* **Python 3** cùng thư viện **PyGObject / GTK3** (`python3-gi`, `gir1.2-gtk-3.0`)
* Bộ công cụ **FFmpeg** (`ffmpeg`, `ffprobe`, `ffplay`) — nếu chưa cài đặt trên Debian/Ubuntu/Mint, SplitTracks sẽ đề xuất cài đặt chỉ với một cú nhấp chuột khi khởi động.
* **GNU gettext** (tùy chọn, để biên dịch các gói ngôn ngữ từ mã nguồn)

### Cài đặt các gói phụ thuộc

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

## Biên dịch & Cài đặt

```bash
# Biên dịch bản dịch và dấu thời gian bản dựng
python3 build.py

# Cài đặt toàn hệ thống (mặc định PREFIX=/usr)
sudo python3 build.py install
```

Gỡ cài đặt khỏi hệ thống:
```bash
sudo python3 build.py uninstall
```

---

## Phím tắt

| Phím tắt | Chức năng |
| :--- | :--- |
| `Ctrl+O` | Chọn thư mục làm việc (**Tệp → Mở thư mục**) |
| `F5` / `Ctrl+R` | Làm mới danh sách tệp |
| `Ctrl+Alt+S` | Mở menu **Tệp → Cài đặt** (ngôn ngữ, kích thước biểu tượng & giao diện tối) |
| `F2` | Bật/tắt chỉnh sửa ranh giới bài hát (**Bản nhạc → Kích hoạt chỉnh sửa thời gian**) |
| `[` / `]` | Đặt vị trí phát hiện tại làm mốc `Bắt đầu` / `Kết thúc` (trong chế độ Chỉnh sửa) |
| `Alt+S` | Bắt đầu tách bài hát (**Bản nhạc → Tách các bản nhạc**) |
| `Tab` / `Shift+Tab` | Chuyển tiêu điểm giữa danh sách tệp, danh sách bài hát và các trường ID3 |
| `Enter` / Nhấp đúp | Mở tệp bằng trình phát mặc định (trái) hoặc phát bài hát qua `ffplay` (phải) |
| `Space` | Đánh dấu tách hàng loạt (trái) hoặc Phát / Tạm dừng nghe thử bài hát (phải) |
| `Left` / `Right` | Tua lùi / tua tới 5 giây khi nghe thử |
| `+` / `-` / `M` | Điều chỉnh âm lượng chính hệ thống (`±5%`) và Tắt tiếng (Mute) |
| `Esc` | Dừng nghe thử và đặt lại về đầu bài, hoặc đưa tiêu điểm về danh sách |
| `F1` | Mở **Hướng dẫn sử dụng** tích hợp (**Trợ giúp → Hướng dẫn sử dụng**) |
| `Ctrl+Q` / `Ctrl+W` | Thoát ứng dụng (**Tệp → Thoát**) |

---

## Giấy phép

MIT License.
