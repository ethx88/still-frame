> **Bản thử 0.5:** build macOS dùng bộ bám mask Swift mặc định, không cần OpenCV. Vision chỉ là tùy chọn thử nghiệm. Chưa build hoặc chạy .app trên Mac. Xem SWIFT-TRACKER.md.

# Stillframe • Cài và chạy trên Mac

Đây là **bản mã nguồn để build trên Mac**, không phải tệp cài đặt đã được Apple công chứng. Chưa xác nhận được quyền quay, webcam, phát video bằng AppKit và thao tác Finder trên máy Mac thật. Xem [phạm vi và cách kiểm thử](QA.md).

### Phân biệt ba loại tệp

- **ZIP mã nguồn** chứa mã và video demo tổng hợp, không phải bản sao dự án của bạn.
- **Bản sao dự án để dựng tiếp** nên được giữ riêng tư; sao lưu cả thư mục dự án, gồm bản ghi gốc và tệp project.json. Chỉ sao lưu project.json không giữ được hình và tiếng.
- **MP4 đã kiểm tra** dùng để mở xem hoặc gửi cho người được phép xem. Nó không thay thế thư mục dự án có thể chỉnh sửa.

## 1. Chuẩn bị

Cần macOS 15 trở lên, Apple Silicon hoặc Intel, cùng các công cụ sau:

| Công cụ | Phiên bản | Kiểm tra |
| --- | --- | --- |
| Xcode hoặc Command Line Tools có Swift và macOS SDK | SDK 15+ | `xcrun --sdk macosx --show-sdk-version` |
| [Native Shell của Longbridge](https://github.com/longbridge/nsh/releases/tag/v0.9.0) | 0.9.x, đã thử bản 0.9.0 trên Linux | `nsh --version` |
| Node.js | 22+ | `node -v` |
| Python 3 | 3.9+, thư viện chuẩn | `python3 --version` |
| [FFmpeg đầy đủ](https://formulae.brew.sh/formula/ffmpeg-full), kèm ffprobe | 7+, có libx264, AAC, libass, alimiter, palettegen và paletteuse | `ffmpeg -version` |

Để xuất **HEVC**, cần thêm bộ mã hóa `libx265` trong FFmpeg. Các bộ lọc `highpass`, `afftdn` và `loudnorm` dùng cho xử lý âm thanh nâng cao. Nếu thiếu, `--doctor` sẽ cảnh báo mà không chặn các tính năng khác.

Chỉ cài những phần còn thiếu. Nếu chưa có công cụ của Apple, dùng `xcode-select --install` và đợi đến khi cài xong. Nếu đã dùng Homebrew:

```sh
brew install node python ffmpeg-full
```

Giao diện dùng TSX chạy trên Native Shell, nên không cần cài Rust riêng. **Không dùng `cargo install nsh`** vì có công cụ dòng lệnh khác trùng tên. Theo [hướng dẫn Native Shell](https://nsh.dev/docs/installation/), có thể dùng `brew install longbridge/tap/nsh` nếu công thức hiện tại vẫn là 0.9.x. Để chọn đúng bản đã thử, tải **một** gói chính thức theo `uname -m`:

| Mac | Gói NSH 0.9.0 | SHA-256 của gói |
| --- | --- | --- |
| Apple Silicon | [nsh-macos-arm64.tar.gz](https://github.com/longbridge/nsh/releases/download/v0.9.0/nsh-macos-arm64.tar.gz) | `eed54ce5bdcafee33fcc99d63203b5bfcae478cb805c72df35c8b65aa27a9913` |
| Intel | [nsh-macos-x86_64.tar.gz](https://github.com/longbridge/nsh/releases/download/v0.9.0/nsh-macos-x86_64.tar.gz) | `e27d99b9fc0570549ad4589099aa2162baebabd48396e5487ceb6a462c3ee061` |

Đối chiếu bằng `shasum -a 256 <đường-dẫn-gói>` trước khi giải nén. Giữ nguyên thư mục có cả `bin/` và `runtime/`, ví dụ `~/Tools/nsh-0.9.0`. Nếu ứng dụng khác dùng NSH 0.10, giữ nó ở một thư mục khác, không cài đè lên bản 0.9.0.
Kiểm tra đúng bản 0.9.0 mà không thay `PATH` chung:

```sh
"$HOME/Tools/nsh-0.9.0/bin/nsh" --version
```

## 2. Tạo ứng dụng

Giải nén mã nguồn. Trong Terminal, chuyển đến thư mục chứa `bridge.mjs`, rồi chạy:

```sh
PATH="$HOME/Tools/nsh-0.9.0/bin:$PATH" bash scripts/setup.command --doctor
PATH="$HOME/Tools/nsh-0.9.0/bin:$PATH" bash scripts/setup.command
PATH="$HOME/Tools/nsh-0.9.0/bin:$PATH" bash scripts/run.command
```

- `--doctor` kiểm tra phiên bản, bộ lọc và trình biên dịch, không cài thêm gì.
- `setup.command` biên dịch bằng Swift, kiểm tra đóng gói Native Shell và tạo **build/Stillframe.app** có chữ ký ad hoc trên máy. Không cần tài khoản Apple Developer.
- `run.command` tự build nếu thiếu ứng dụng hoặc mã đã thay đổi. Cũng có thể mở trực tiếp **build/Stillframe.app** bằng Finder. Không mở riêng **Stillframe Capture.app** bên trong.
- Bản build ghi nhớ đường dẫn công cụ đã chọn. Khi mở bằng Finder, Stillframe kiểm tra phiên bản ở đường dẫn NSH đã lưu, không dò bản khác trong `PATH`. Nếu NSH đã bị thay bằng bản ngoài 0.9.x, ứng dụng dừng trước khi đóng gói giao diện hay mở dự án. Dùng lại thư mục 0.9.0 và chạy lệnh setup ở trên; Stillframe không tự tải hay ghi đè NSH.
- Không di chuyển hay gỡ NSH, FFmpeg, Python, Node hoặc Xcode sau khi build. Nếu đổi vị trí hoặc phiên bản, chạy lại `setup.command`. Không phân phối .app này như bộ cài độc lập.

## 3. Thử trước khi cấp quyền

Chọn **Open demo**. Đoạn mẫu 5 giây có hình đại diện mô phỏng webcam và dữ liệu chuột dựng sẵn. Ứng dụng không ghi hình, màn hình hay âm thanh của anh trong bước này. Chọn **Frame** để đổi nền, **Zoom** để chỉnh vùng phóng, rồi **Render preview** để xem kết quả đã dựng. Dùng **Export MP4** hoặc **GIF**. Chọn **Copy path** rồi nhấn ⇧⌘G trong Finder và dán đường dẫn.

### Chọn cách xuất MP4

- **H.264 + Balanced** là mặc định. Đây là lựa chọn hợp lý để gửi bản xem thử khi chưa biết máy người nhận.
- **HEVC** dùng `libx265` và gắn nhãn `hvc1`. Nếu FFmpeg không có bộ mã hóa này, ứng dụng báo lỗi, không tự chuyển sang H.264. Hãy chọn lại H.264 hoặc cài FFmpeg có `libx265`.
- **Draft** ưu tiên tốc độ, **Balanced** cân bằng thời gian và độ nét, **High** ưu tiên giữ chi tiết, nhất là chữ nhỏ. **GIF** dùng bảng màu riêng và không có tiếng. Các tùy chọn codec, chất lượng MP4 không ảnh hưởng đến GIF.
- **Render preview** tạo bản nháp H.264. Để kiểm tra độ sắc nét, màu và âm thanh cuối cùng, mở chính tệp vừa xuất.

## 4. Quay thật

1. Đóng các cửa sổ chứa thông tin nhạy cảm. Chọn **New recording → Load sources**. macOS có thể hỏi quyền khi đọc danh sách cửa sổ.
2. Trong **System Settings → Privacy & Security**, chỉ cho phép **Screen & System Audio Recording** với tiến trình anh vừa mở. Tùy đường khởi chạy, macOS có thể hiển thị Stillframe, Stillframe Capture hoặc Terminal. Nếu tên ứng dụng lạ, không cấp quyền. Nếu cần, thoát và mở lại.
3. Chọn **Window** để chỉ quay một cửa sổ. **Display** quay toàn màn hình còn **Region** dùng tọa độ theo point, từ góc trên trái. Hình chọn vùng chỉ là sơ đồ. Mic, camera và âm thanh hệ thống mặc định tắt. Chỉ bật những nguồn cần dùng và xác nhận [quyền camera/micrô của Apple](https://developer.apple.com/documentation/bundleresources/requesting-authorization-for-media-capture-on-macos) khi mong muốn.
4. Chọn **Start recording**, chờ đếm ngược. Dừng bằng **Stop recording** hoặc nút đỏ trên thanh menu. Dùng ⇧⌘2 nếu ứng dụng hiện phím tắt này. Chờ trình chỉnh sửa mở rồi mới thoát.
5. Đổi tên dự án, chỉnh và xuất. **Source** là bản ghi màn hình gốc, không thể hiện đầy đủ con trỏ, webcam, âm thanh riêng hay hiệu ứng. Dùng bản **Draft** sau khi dựng để kiểm tra các lớp này.

## Dữ liệu và tùy chọn

Mỗi dự án có thư mục riêng trong `~/Movies/Stillframe`. Tệp gốc vẫn chứa cả vùng đã che và phần hình, âm thanh đã cắt. Khi cần giấu thông tin, dùng lớp che kín thay vì làm mờ, rồi kiểm tra lại các đoạn có zoom, cuộn và di chuyển cửa sổ trong video đã xuất. Khi chia sẻ, chỉ gửi tệp **đã xuất** sau khi xem lại. Thay đổi vị trí lưu bằng đường dẫn tuyệt đối:

```sh
STILLFRAME_DATA="$HOME/Movies/Stillframe-Test" bash scripts/run.command
```

**Nếu hết chỗ lưu dự án sau khi dừng quay:** Khi thông báo cho biết tệp gốc đã được giữ, xem tên thư mục trong thông báo (hoặc bấm **Details**). Trong Finder, mở `~/Movies/Stillframe`, hoặc thư mục gốc anh đã đặt bằng `STILLFRAME_DATA`, rồi tìm đúng tên đó. `screen.mov` là bản quay gốc, chưa qua cắt hoặc che, không phải bản xuất để chia sẻ. Nếu chưa có `project.json`, lần quay sẽ không hiện trong **Projects**; bấm **Start recording** sẽ tạo lần quay mới.

Có thể nhập phụ đề thủ công. Để chép lời từ micrô bằng máy cục bộ, cài [whisper-cli](https://github.com/ggml-org/whisper.cpp/tree/master/examples/cli) và chuẩn bị sẵn mô hình đa ngôn ngữ phù hợp. Ứng dụng không tự tải mô hình:

```sh
STILLFRAME_WHISPER_MODEL="$HOME/models/ggml-base.bin" \
STILLFRAME_WHISPER="$(command -v whisper-cli)" \
bash scripts/run.command
```

Tùy chọn qua biến môi trường chỉ áp dụng cho lần chạy đó trong Terminal. Ứng dụng tạo một giao diện tạm, ghép với dịch vụ trên `127.0.0.1:7462` bằng mã phiên riêng rồi dọn thư mục tạm khi đóng bình thường. Không sao chép tệp kết nối, không mở cổng ra mạng và không chạy đồng thời hai phiên. [Chi tiết dịch vụ nội bộ](BRIDGE.md).

**Nếu gặp lỗi:** kiểm tra `bash scripts/setup.command --doctor`, thử lại với **Open demo**, rồi kiểm tra quyền và chỗ trống. Nếu cổng 7462 đang được dùng, đóng phiên Stillframe trước rồi mở lại. Nếu công cụ macOS chặn gói tải về, kiểm tra nguồn và chữ ký; không tắt Gatekeeper hoặc bỏ qua cơ chế bảo vệ.
