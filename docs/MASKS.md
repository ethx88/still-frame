> **Bản thử 0.5:** bộ Swift là mặc định trong cách build Mac. OpenCV dưới đây mô tả bộ so sánh 0.3 và công cụ tạo fixture. Bước bám bằng Swift không cần OpenCV/NumPy; xem SWIFT-TRACKER.md.

# Highlight và vùng nhạy cảm

- **Highlight** khoanh vùng muốn người xem chú ý, có màu và độ đậm viền.
- **Sensitive** gồm **Blur** (chỉnh mức độ mờ) và **Solid** (che bằng màu đặc). Khi nội dung nhạy cảm, ưu tiên Solid, sau đó kiểm tra file xuất. Blur là hiệu ứng thị giác, không bảo đảm thông tin không thể đọc hoặc phục hồi.
- Khoảng thời gian và tọa độ luôn thuộc **bản quay gốc**. App áp dụng chúng trước khi zoom, nên điểm theo dõi đi cùng nội dung khi đổi khung. Cắt/đổi tốc độ không dời vị trí gốc của vùng che. **Source** là hình gốc kèm đường hướng dẫn, không phải video đã che. **Draft** là hình đã dựng.

## Cho mask tự bám theo cuộn trang hoặc cửa sổ

Chạy trên bản ghi đã có, không đọc bàn phím, không tra cứu cửa sổ đang mở, không gửi khung hình qua mạng. Tracking tìm lại mẫu hình ảnh quanh vùng được chọn, không phải bộ nhận diện tự động mọi thông tin nhạy cảm.

1. Trong bản gốc, chọn khoảng thời gian và vẽ vùng tại một khung thấy rõ mục tiêu. Chọn vùng có đường nét/sắc độ riêng thay vì vùng phẳng hoặc các hàng giống hệt nhau. Chừa một ít lề quanh phần cần che. Tracking bám vị trí với kích thước vùng cố định; khi mục tiêu đổi kích cỡ hoặc bị cắt một phần, nên chia đoạn và chọn lại.
2. Chọn vùng và chạy **Track**. App tìm trước/sau khung tham chiếu đã chọn. Mỗi lần theo dõi tối đa 99 giây; với clip dài hãy chia đoạn. Nếu bị che, cuộn ra ngoài màn hình, nhảy cảnh hoặc đổi hình quá nhiều, vùng có thể mất dấu.
3. Xem **Render preview** và rà soát video xuất. Khi bộ theo dõi đánh dấu mất dấu, bản dựng sẽ ngừng hiện Highlight; với Sensitive, một lớp màu đặc che toàn bộ **khung màn hình nguồn** (không che webcam, âm thanh hoặc các track khác). Hãy chia đoạn và chọn lại mẫu nếu che quá rộng. Cạnh trang hoặc cửa sổ không chứa phần đang ở ngoài khung ảnh.
4. Nếu vùng bám nhầm dù hệ thống báo tìm thấy, hãy chọn điểm tham chiếu khác hoặc chỉnh tay. Không chia sẻ file gốc hoặc project track với người không được phép xem.

## Phụ thuộc tùy chọn

Tracking cần OpenCV headless + NumPy cho **cùng Python** mà trình build/launcher chọn. Các mask cố định, hiệu ứng và xuất file vẫn chạy nếu chưa cài.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install opencv-python-headless numpy
bash scripts/setup.command
bash scripts/run.command
```

Nếu Finder vẫn dùng trình thông dịch cũ, chạy lại setup với môi trường trên rồi mở lại ứng dụng. Theo dõi chạy cục bộ và có thể mất thời gian trên đoạn dài; không chạy đồng thời với kết xuất hoặc ghi màn hình. Xác minh ngay trên file xuất rằng tất cả đối tượng cần che đã được che, nhất là trước/sau các điểm cắt và khi cửa sổ di chuyển nhanh.

**0.5.1:** Không xuất hoặc bám mask trên nguồn có metadata xoay/lật chưa xử lý. Trước khi dùng mask, chuyển video về đúng chiều trong pixel, sau đó vẽ lại vùng che và kiểm tra file xuất. Nếu lỗi, Stillframe không thay file xuất đã có.
