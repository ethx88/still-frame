# Stillframe (bản thử): Bắt đầu trên Mac

Stillframe dùng Native Shell cho giao diện và ScreenCaptureKit của Apple để quay màn hình. Đây là bản mã nguồn để tự build, chưa phải bộ cài đã được Apple ký và công chứng.

1. Trên **macOS 15 trở lên**, cài Xcode hoặc bộ công cụ có macOS SDK 15+, Native Shell **v0.9.0**, Node.js **22+**, Python 3 và FFmpeg có libx264, libass. Xem `docs/SETUP.md` để kiểm tra và chọn đúng NSH nếu đã cài thêm bản 0.10.
2. Giải nén, mở Terminal tại thư mục chứa `scripts`, rồi chạy:

   ```sh
   bash scripts/setup.command
   bash scripts/run.command
   ```

3. Bấm **Open demo** nếu muốn thử dựng video mẫu trước, không cần cấp quyền quay. Khi quay thật, chọn **một cửa sổ không chứa thông tin riêng tư** trong vài giây. Chỉ cấp quyền quay màn hình, mic hoặc camera mà anh muốn dùng. Nếu macOS yêu cầu khởi động lại sau khi cấp quyền, hãy thoát rồi chạy lại.
4. Dừng quay, thử cắt clip, chỉnh zoom, vẽ mask hoặc đổi viền. Bấm **Render preview** để xem bản dựng, rồi xuất MP4 hoặc GIF. Chọn **H.264** để dễ mở trên nhiều thiết bị; **HEVC** cần bộ mã hóa hỗ trợ. Theo mặc định, dự án và file xuất nằm trong `~/Movies/Stillframe`. App không tự tải video lên mạng.

Bản 0.5.10 giảm phép tính khi phát hoặc tua timeline có từ 64 đoạn, và sửa lỗi một số khung hình lọt qua mép cắt khi dựng dự án nhiều đoạn không dùng mask. Phần mask không đổi. Bản này đã kiểm tra trên Linux, chưa chạy thử trên Mac.

Bản 0.5.9 sửa lỗi Track motion từ chối vùng che tới cuối một số file có luồng hình bắt đầu muộn. Kiểm tra bản xuất; app vẫn che toàn bộ lớp màn hình nếu mất dấu vùng nhạy cảm.

`bash scripts/check.sh` chạy các phép kiểm tra có thể tự động hóa. Kiểm tra ghi hình, quyền hệ thống và đồng bộ mic/camera thực tế cần một máy Mac. Các tính năng chưa có gồm link xem video qua cloud và quay iPhone/iPad qua USB.

Bản 0.5.8 tăng tốc tạo bản xem trước cho một đoạn cắt muộn đủ điều kiện, kể cả khi có webcam và âm thanh. Không đổi thao tác xuất. Nếu cần dùng cách đọc cũ cho dự án có webcam, đặt `STILLFRAME_FAST_DRAFT_CAMERA=0` khi mở ứng dụng.

Nếu cần che dữ liệu, dùng **Solid** và kiểm tra file đã xuất. **Blur** không bảo đảm che được thông tin; bản ghi gốc vẫn còn nguyên trong thư mục dự án.

## Vùng che tự bám

Trong **Mask**, chọn **Highlight** để khoanh vùng hoặc **Sensitive** để làm mờ hay che kín. Có thanh chỉnh độ mờ. Track bám theo hình ảnh đã quay, không đọc cửa sổ đang mở. Xem `docs/MASKS.md` để cài tuỳ chọn theo dõi và cách kiểm tra khi mất dấu.

Bản 0.5 có bộ bám mask Swift đã chạy trên Linux, không cần OpenCV ở bước bám. Phần build và quay trên macOS vẫn chưa được kiểm chứng. Xem docs/SWIFT-TRACKER.md.
