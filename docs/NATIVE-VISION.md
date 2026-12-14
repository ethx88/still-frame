> **Ghi chú 0.5:** Vision là backend thử nghiệm, không còn là mặc định. Khi có Mac, bật thử bằng STILLFRAME_BUILD_VISION=1 bash scripts/setup.command, chạy test bên dưới, rồi khởi chạy bằng STILLFRAME_BUILD_VISION=1 STILLFRAME_USE_VISION=1 bash scripts/run.command. Backend Swift đã chạy được trên Linux là đường mặc định của bản thử mới.

# Bản thử Apple Vision cho Stillframe 0.4

## Đã viết

Bản thử dùng Swift + AVFoundation + Apple Vision để theo dõi vùng ảnh trên video đã ghi. Trình dựng và định dạng dự án không đổi. Bộ build macOS biên dịch một helper, ký cục bộ cùng bundle và chạy `--version`; bridge gọi helper bằng file JSON của vùng đã chọn. App build trên Mac dùng Vision cho **Track motion**, không tự chuyển sang OpenCV nếu lỗi. Nhánh Linux tiếp tục dùng backend OpenCV để chạy bộ kiểm thử so sánh.

- Theo dõi hai phía của khung tham chiếu. Khung được giải mã cục bộ; phần đi lùi dùng các đoạn nhỏ trong bộ nhớ, không tạo thư mục ảnh chụp.
- Đổi hệ tọa độ Vision về hệ tọa độ của trình dựng. So cả độ tự tin của Vision và độ giống mẫu sáng tối ban đầu; bác bỏ nhảy vị trí hoặc thay đổi kích thước vượt ngưỡng.
- Khi không chắc, dừng theo hướng đó và đánh dấu đoạn còn lại là mất dấu. Bản dựng che lớp màn hình nguồn với vùng Nhạy cảm hoặc bỏ Highlight. Bản thử **chưa tự tìm lại** sau khi mất dấu; chia đoạn và chọn điểm tham chiếu khác. Chưa hỗ trợ nguồn xoay, theo dõi vật ngoài khung, hay đảm bảo không bám nhầm trên cảnh lạ.

## Kiểm chứng cần làm trên Mac

Máy Mac chạy macOS 15 trở lên, công cụ theo `SETUP.md`. Từ bản mã nguồn 0.4:

```sh
bash scripts/setup.command
python3 -B scripts/check-vision-mac.py
bash scripts/run.command
```

Lệnh giữa tạo video mẫu có cả chuyển động trước/sau điểm chọn và che khuất. Nó gọi **helper thật trong bundle**, không có OpenCV. Test thất bại thì chưa đánh dấu tính năng native đạt. Sau đó thử **Open demo**, thêm vùng **Sensitive**, kéo timeline, **Track motion** và kiểm tra **Draft** và file xuất. Lặp với video tự tổng hợp có cuộn trang, kéo cửa sổ, mất dấu, chữ lặp và khoảng nguồn tĩnh. Không dùng bản ghi nhạy cảm chưa được phép.

## Giới hạn xác minh

Đã triển khai mã nguồn và đường gọi helper; kiểm thử trên Linux được logic chung và giả lập việc gọi executable. Trên Linux chỉ phân tích cú pháp phần gọi framework Apple, **không typecheck/link được SDK macOS và chưa kiểm chứng Vision chạy thật, độ mượt, Finder hay quyền quay**. Bản 0.3 đã gửi trước vẫn là bản đối chiếu. Bản thử bỏ OpenCV ở riêng bước theo dõi trên Mac, chưa bỏ Node/Python/FFmpeg ở các phần còn lại và chưa có bộ cài đã notarize.

Tài liệu nền: [Apple Vision: theo dõi đối tượng qua một chuỗi khung](https://developer.apple.com/documentation/vision/tracking-multiple-objects-or-rectangles-in-video), [AVAssetReader](https://developer.apple.com/documentation/avfoundation/avassetreader).
