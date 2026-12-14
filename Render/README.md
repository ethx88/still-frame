# Xuất video Stillframe

Chạy từ thư mục gốc bằng Python 3.9+ và FFmpeg 7+ có ffprobe, libx264, AAC và libass. Trên Mac, dùng bản Homebrew `ffmpeg-full`. Biến môi trường `STILLFRAME_FFMPEG` và `STILLFRAME_FFPROBE` cho phép chọn tệp thực thi.

```sh
python3 Render/render.py --project "/đường/dẫn/project.json" --output demo.mp4 --width 1920 --height 1080 --fps 30
python3 Render/render.py --project "/đường/dẫn/project.json" --output draft.mp4 --width 960 --quality draft
python3 Render/render.py --project "/đường/dẫn/project.json" --output demo.gif --width 960 --fps 15
```

## Đầu ra và chất lượng

- Tài nguyên nằm trong thư mục chứa JSON. Thời gian tính bằng giây theo bản gốc, tọa độ từ 0 đến 1 với gốc ở góc trên bên trái. Xem `Core/README.md`. Trình xuất áp dụng các zoom đã lưu, không tự tạo thêm.
- Nếu chỉ chọn chiều rộng hoặc chiều cao, chiều còn lại dựa trên `style.aspect`. Nếu chọn cả hai, khung hình có đúng kích thước đó và không kéo méo bản quay. Mỗi chiều là số chẵn từ 64 đến 4096 px. Tốc độ từ 1 đến 60 fps.
- MP4 mặc định dùng `--codec h264 --quality balanced`. Bản `draft` ưu tiên tốc độ và có thể giảm độ phân giải trước khi zoom. Bản `high` ưu tiên chi tiết. Tùy chọn `--codec hevc` cần libx265 và dùng nhãn `hvc1`. GIF bỏ qua hai tùy chọn trên, không có âm thanh và có độ phân giải thời gian 1/100 giây.
- Khi xuất MP4, âm thanh hệ thống và micrô có âm lượng riêng. Bật `micNoiseReduction` để dùng bộ lọc thông cao và giảm nhiễu FFT trên micrô. Bật `normalizeAudio` để cân bằng bản trộn về mục tiêu khoảng −16 LUFS; đoạn quá ngắn chỉ dùng bộ giới hạn mức đỉnh.
- Tệp đích chỉ được thay thế sau khi FFmpeg thành công và ffprobe xác nhận định dạng. Không dùng đường dẫn tệp gốc làm đích. `--progress` in các dòng JSON có trường `progress` trong khi xử lý. Dòng cuối mô tả tệp hoàn tất. Khi lỗi, mã thoát khác 0 và thông báo ở stderr.

## Vùng che và hiệu ứng

```json
{
  "masks": [
    {"kind": "solid", "start": 0.4, "end": 2.7, "x": 0.1, "y": 0.2, "width": 0.35, "height": 0.1, "color": "#111827"}
  ]
}
```

- Mỗi dự án có tối đa 64 vùng. `x,y` chỉ góc trên bên trái trên bản quay gốc, không phải trên nền trang trí. Mặc định hình chữ nhật cố định trong khung nguồn. Khi bật theo dõi, vị trí thay đổi theo dữ liệu chuyển động, còn kích thước không đổi. Các vùng được vẽ trước khi phóng to và theo thời gian của phần được giữ lại sau cắt hoặc chỉnh tốc độ.
- Chọn `solid` để phủ màu đặc. Trình xuất làm tròn ra ngoài đến biên điểm ảnh và khung hình, thêm khoảng đệm hai pixel nguồn. Chọn `blur` để làm mờ hoặc `highlight` để vẽ đường viền, với `strength` từ 0 đến 1. **Không coi làm mờ là cách xóa thông tin nhạy cảm.** Xem kỹ từng khung hình trước và sau vùng che; kiểm tra cả phụ đề, con trỏ, webcam và âm thanh. Tệp gốc luôn giữ nguyên.
- Trong `style`, `backgroundGradient` là màu cuối của nền chuyển sắc chéo hoặc `null` để dùng một màu. `shadow` bật bóng; `borderWidth` (0–64 px) và `borderColor` điều chỉnh viền màn hình. `effect` có ba giá trị `none`, `mono`, `warm`. `clickColor` đổi màu vòng nhấp chuột. Con trỏ được dựng từ dữ liệu vị trí, không tái tạo mọi hình dạng của hệ thống. Phụ đề được ghi trực tiếp lên video.
- `cameraShape` hỗ trợ `circle`, `rounded` và `square`. Dùng `cameraBorderWidth` (0–32 px) và `cameraBorderColor` để chỉnh viền webcam. Khi bật `cameraAvoidClicks`, webcam chuyển sang góc khác nếu sắp che điểm nhấp. Các trường màu dùng định dạng `#RRGGBB`.

## Theo dõi vị trí

Trường tùy chọn `tracking` trong mỗi vùng chứa `keyframes: [{t, x, y}]` và `lost: [{start, end}]`. Tọa độ là góc trên trái trong bản quay gốc. Mỗi vùng theo dõi dài tối đa 99 giây, 6.000 mẫu vị trí và 3.000 khoảng mất dấu. Mỗi dự án có tối đa 8 vùng theo dõi và 18.001 mẫu. Trình xuất đọc dữ liệu đã lưu, không cần chạy lại quá trình dò chuyển động khi xuất.

Trình xuất nội suy trong từng khoảng có mẫu hợp lệ; không nối qua khoảng mất dấu. Khi mất dấu hoặc không còn mẫu hợp lệ, vùng `solid` hay `blur` khiến **toàn bộ hình màn hình nguồn chuyển sang màu đen** trong khoảng đó. Đường viền `highlight` tạm ẩn. Webcam, con trỏ, phụ đề, âm thanh và nền trang trí là các lớp riêng, không bị che theo. Trình xuất có thể mở rộng thời gian che đến biên khung hình. Vùng phủ màu đặc được đệm thêm ít nhất 4 pixel nguồn ở mỗi phía có đủ chỗ.

Thuật toán có thể bám nhầm vật thể mà không báo mất dấu. Hãy kiểm tra video đã xuất và điều chỉnh vùng che nếu cần trước khi chia sẻ.

## Kiểm thử

```sh
python3 -B Render/test_render.py
python3 -B Render/test_visuals.py
python3 -B Render/test_tracked.py
python3 -B Render/test_av_enhance.py
python3 -B Render/test_export_v2.py
```

Các kiểm thử dùng nguồn giả lập, đọc lại điểm ảnh và âm thanh sau khi xuất. Không cần cấp quyền quay. Chúng không thay thế thử nghiệm trên Mac thật.
