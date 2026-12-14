# Stillframe 0.5: bám mask bằng Swift

Bản thử dùng Swift Foundation để tìm lại vùng ảnh đã chọn theo thời gian.
Bước **theo dõi** không cần OpenCV, NumPy hay Apple Vision. FFmpeg cấp khung
xám và dựng video; Node/Python của app và bộ kết xuất vẫn còn. Kịch bản build
Mac mặc định dùng bộ Swift; Apple Vision giữ làm đường thử riêng.

Dữ liệu dự án giữ nguyên. Vùng bám chạy hai phía của khung chọn, giữ kích thước
và có thể tìm lại nếu dấu hiệu đủ rõ. Vùng lặp, ảnh phẳng, bị che, đổi kích
thước hoặc nhảy quá nhanh có thể bị đánh dấu mất dấu. Khi mất dấu,
Sensitive che lớp hình nguồn, không che lớp khác hay file gốc; Highlight tạm
ẩn. Không coi Blur hoặc tracking là chứng nhận che dữ liệu: luôn xem file xuất.

## Chạy thử

```sh
swiftc -O -swift-version 5 -parse-as-library NativeTracker/TrackingContract.swift NativeTracker/Portable/*.swift -o /tmp/stillframe-track-swift
python3 -B tests/check-live-ui.py --swift-tracker /tmp/stillframe-track-swift
```

Bài thử thứ hai dùng giao diện Native Shell headless, bridge thật, executable
Swift thật và FFmpeg. Cần Native Shell trên PATH, không cần OpenCV.
Bài thử cuộn, kéo cửa sổ và che khuất:
`python3 -B tests/check-mask-motion.py --tracker /tmp/stillframe-track-swift`.
Bài thử 60 fps với cuộn đảo chiều và kéo chéo nhanh:
`python3 -B tests/check-fast-mask.py --tracker /tmp/stillframe-track-swift`.
Ở 0.5.2, Swift chấp nhận dịch nhanh giữa hai khung liền kề khi cả hai đều
khớp mạnh với mẫu gốc và không có vị trí cạnh tranh. Mất dấu, mẫu lặp,
chuyển động lớn hơn ngưỡng hoặc hình biến dạng vẫn có thể cần che dự phòng.
Bài thử đọc từng khung xuất để kiểm tra Sensitive che kín vùng đã chọn,
Highlight bám đúng vùng và ẩn khi mất dấu; đồng thời kiểm tra mốc thời gian
60 fps. OpenCV/NumPy chỉ tạo hình thử và kiểm tra pixel, không phải phụ thuộc
của executable.

0.5.3 tìm nhanh trên ảnh thu nhỏ, rồi so lại các ứng viên bằng điểm ảnh gốc
trên video ngang 1.920 × 1.080. Việc này tránh việc dịch dưới
một pixel trên ảnh thu nhỏ bị hiểu nhầm là đổi vùng. Mỗi ứng viên phải qua bước so khớp chi tiết;
vẫn che dự phòng khi vùng bị khuất hoặc không phân biệt được với bản
sao. Kích thước khác dùng đường xử lý cũ. Kiểm thử riêng:
`python3 -B tests/check-fast-mask-hd.py --tracker /tmp/stillframe-track-swift --near-decoy`.

Đã biên dịch và chạy trên Linux x86-64. Đã thử chuyển động hai hướng từ mốc
chọn, mục tiêu quay lại sau khi mất dấu, vật cản và vùng tương tự, nguồn phóng
lớn, input hỏng và bảo toàn file đầu ra cũ khi lỗi. Chưa kiểm chứng Apple SDK,
bundle, quyền quay, ScreenCaptureKit, AppKit hoặc Vision trên macOS. Đây không
phải file cài .app hay ứng dụng Android.
