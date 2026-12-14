# Stillframe 0.5 thử trên máy cloud

Nền thử: Linux x86-64, Swift 6.1.2 (chế độ Swift 5), FFmpeg 7.1.6, Node.js, Python và Native Shell CLI v0.9.0. Không dùng nội dung người dùng, máy người dùng hay máy CI bên ngoài.

- Biên dịch Swift tracker thành executable và chạy thật. Bộ mã này không import OpenCV/NumPy hoặc framework Apple. FFmpeg giải mã và xuất hình.
- Chạy giao diện NSH headless với bridge và Swift tracker thật, trên Python mặc định không có OpenCV. Giao diện tạo mask, theo dõi, dựng và xuất H.264 2,500 giây như mong đợi.
- 5 bài thử chuyển động của bộ so sánh chạy lại bằng executable Swift: hai hướng từ khung tham chiếu, nguồn phóng lớn, che khuất và điểm trùng, mẫu thiếu chi tiết, đầu vào sai không ghi đè kết quả cũ. OpenCV chỉ được dùng để tạo/đọc fixture trong bộ này.
- Video mô phỏng cuộn trang, kéo cửa sổ và mất dấu đã xuất 165 khung trong 5,5 giây. Các điểm đã kiểm tra trùng vị trí kỳ vọng; điểm mất dấu quanh 3,58–4,42 giây được che trên bản xuất.
- Chưa xác minh thật trên Mac: biên dịch bundle, Apple Vision, AppKit, quyền quay, quay/thu âm, đồng bộ A/V và độ mượt lúc tương tác. Không xem kết quả Linux là chứng nhận của .app.

## Hotfix 0.5.1: rotated source masks

Reproduced on Linux: an FFmpeg MOV with a 90-degree display matrix, a red synthetic target and a correctly placed visible-space solid mask still exposed red pixels in the old export. The renderer and both local tracking routes now reject unsupported display transforms before publishing any masked result, preserving a prior export if present. The fixture verifies rotation rejection and successful ordinary upright export. No macOS runtime was used.
