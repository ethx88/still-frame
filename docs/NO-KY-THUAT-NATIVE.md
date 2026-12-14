# Stillframe 0.3: Nợ kỹ thuật và hướng native trên macOS

**Ngày ghi nhận: 13/12/2026.** Tài liệu này ghi lại hiện trạng và hướng giải quyết, không phải cam kết đã triển khai. Bản 0.3 đã qua kiểm thử trên Linux với video tổng hợp, gồm giao diện Native Shell headless, theo dõi vùng ảnh, che khi mất dấu và xuất video. **Chưa có file `.app` được build và kiểm thử trên Mac thật.** Mã nguồn hiện có giao diện Native Shell nhắm AppKit và bộ ghi Swift nhắm ScreenCaptureKit; bridge dùng Node.js, tracking dùng Python/OpenCV, dựng và mã hóa dùng FFmpeg.

## 1. P0: Build và kiểm thử một bản .app trên Mac

- **Nợ:** Chưa xác minh bản build từ Xcode SDK, quyền quay, mic và camera, mở từ Finder, hay phát video trong AppKit. Bản đóng gói hiện tại nhắm chạy cục bộ và có thể cần công cụ ngoài. Đó không phải gói cài độc lập đã ký và notarize.
- **Hướng:** Giữ Native Shell/AppKit và bộ ghi Swift; dùng một Mac thật để build bản cục bộ trước. Thử mở từ Finder, dùng video mẫu trước khi cấp quyền, sau đó quay một cửa sổ thử rồi xuất. Nếu phát hành để người khác tải về, kiểm kê toàn bộ runtime đi kèm và quyền của helper; ký Developer ID, bật Hardened Runtime, notarize và thử mở trên máy sạch. Không tắt Gatekeeper hay lách hộp quyền.
- **Đạt khi:** mở được không cần Terminal sau khi đã cài đúng bản phân phối, từ chối quyền thì không quay, cấp quyền thì chọn đúng nguồn, dừng và xuất được. Ghi rõ phiên bản macOS và kiến trúc đã thử; không suy từ Apple silicon sang Intel. Nếu nói *không cần cài phụ thuộc*, phải xác minh trên máy sạch không có Node, Python, OpenCV và FFmpeg cài sẵn.

Tham khảo: [Native Shell trên macOS](https://nsh.dev/docs/macos/), [ScreenCaptureKit](https://developer.apple.com/documentation/ScreenCaptureKit), [Apple: notarize ứng dụng macOS](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution).

## 2. P0: Tách xử lý chuyển động khỏi việc che an toàn

- **Nợ:** OpenCV hiện bám vị trí hộp cố định theo mẫu ảnh. Cuộn nhanh, hàng lặp, đổi kích thước, kéo cửa sổ một phần ra ngoài hoặc bị che có thể mất dấu hoặc bám nhầm. Khi *phát hiện* mất dấu, Highlight tạm ẩn; Sensitive tô đặc lớp màn hình nguồn. Điều đó không che webcam, phụ đề, âm thanh hay file gốc, và không xử lý bám nhầm mà thuật toán không phát hiện. Blur không phải biện pháp xóa thông tin.
- **Hướng:** Giữ hai nhóm Highlight/Sensitive, độ mờ thuộc Blur, mặc định **Che kín** cho nội dung nhạy cảm. Giữ vùng che trên thời gian và tọa độ của bản gốc, rồi mới cắt, đổi tốc độ hoặc zoom. Có nút nhảy tới điểm mất dấu, chọn lại khung tham chiếu và dựng bản xem trước đã áp dụng vùng che. Chỗ nào chưa chắc thì che cả lớp nguồn hoặc yêu cầu chỉnh lại; không tự gán vị trí đoán là “an toàn”.
- **Đạt khi:** giải mã MP4 và kiểm tra pixel ở hai bên mọi điểm cắt/mất dấu; thử cuộn, kéo cửa sổ, nội dung giống nhau, thay đổi tỉ lệ và che khuất. Không dùng footage thật để làm bài thử tự động. Vẫn yêu cầu rà lại file xuất trước khi chia sẻ.

## 3. P1: Bám mask native bằng Swift + Apple Vision

- **Nợ:** Bản 0.3 cần Python/OpenCV/NumPy để tự bám; chưa có tính năng Vision. Thay riêng tracker không tự loại Node hoặc FFmpeg.
- **Hướng:** Làm thử một helper Swift dùng AVFoundation đọc khung theo dấu thời gian và Apple Vision (`VNTrackObjectRequest`, `VNSequenceRequestHandler`) bám vùng đã chọn. Giữ hợp đồng dữ liệu hiện tại: khung tham chiếu, keyframe trên thời gian gốc và khoảng mất dấu. Chuẩn hóa hướng ảnh và gốc tọa độ; xử lý tiến/lùi từ khung tham chiếu, kiểm tra độ tin cậy và xác nhận lại bằng ảnh tham chiếu trước khi báo tìm lại. So hai backend trên cùng fixture: chuyển động dọc, kéo cửa sổ, vùng lặp, thay đổi kích cỡ và mất dấu. Nếu mẫu chữ/đoạn cuộn không bám tốt bằng Vision, giữ lựa chọn bám ảnh hiện tại trong bản thử thay vì ép chuyển.
- **Đạt khi:** xuất đúng vùng theo cả hai hướng, kết quả không thua backend hiện tại trên các bài thử an toàn, có lỗi rõ ràng khi backend không sẵn sàng, và tính năng Vision chạy trên Mac không cài OpenCV.

Tham khảo: [Apple Vision: theo dõi vùng chữ nhật trong video](https://developer.apple.com/documentation/Vision/tracking-multiple-objects-or-rectangles-in-video), [AVAssetReader](https://developer.apple.com/documentation/avfoundation/avassetreader).

## 4. P1: Đo độ mượt và đồng bộ tiếng trên Mac

- **Nợ:** Video mẫu có nhịp khung hình đều khi xuất, nhưng chưa biết số khung rơi lúc ghi, độ trễ tua, nhiệt/CPU khi chạy dài, hay độ lệch tiếng mic/webcam thật.
- **Hướng:** Dùng kịch bản lặp lại với chữ chuyển động, con trỏ, cuộn, zoom, vùng che, webcam và dấu hiệu vỗ tay. Chạy một bài 60 giây và một bài 10 phút ở 1080p, 30 và 60 fps; đo lúc quay, lúc tua và lúc xuất riêng. Ghi số khung bị bỏ, khung lặp khi nguồn đang chạy, độ trễ tua p95, độ lệch A/V đầu/cuối, CPU/bộ nhớ. Phân biệt hình đứng yên hợp lệ với hình đứng vì nghẽn. Chốt ngân sách hiệu năng sau khi có số đo nền; so các lần chạy trên cùng Mac và cùng cấu hình.
- **Hướng tối ưu nếu đo thấy nghẽn:** dùng bản xem trước nhẹ, gộp cập nhật khi kéo timeline, hủy bản dựng cũ khi sửa, không đồng thời xuất nặng khi đang ghi. Cân nhắc VideoToolbox cho H.264/HEVC sau khi so chất lượng và khả năng tương thích. Không dùng số fps ghi trên file xuất để suy ra hiệu năng ghi.

## 5. P2: Tiến tới ít hoặc không có runtime ngoài

**Hướng ít rủi ro:** làm cho bản native đã có mở và quay ổn trước, sau đó thay tracker Python. Nếu mục tiêu là một app chạy không cần Homebrew/Terminal, chọn rõ giữa **đóng gói runtime tương thích trong app** và **thay bằng nền tảng Apple**. Hướng thứ hai có thể dùng Swift/Rust cho bridge, AVFoundation/Core Image hoặc Metal cho dựng, VideoToolbox cho mã hóa; làm từng phần và giữ FFmpeg làm chuẩn so đối nếu cần. Mỗi lần đổi phải giữ hành vi của timecode, mask, âm thanh, MP4/GIF và project cũ. Không cần viết lại giao diện AppKit đang có chỉ để đổi tracker.

Các tính năng kiểu Screen Studio chưa bắt buộc cho bản Mac đầu tiên: quay iPhone/iPad qua USB, chia sẻ qua cloud và chỉnh sửa bằng bản chép lời. Giữ chúng trong danh sách sau, không đánh đổi quyền riêng tư hay độ ổn định để tăng số tính năng.

**Thứ tự đề xuất:** build và đo trên Mac thật → kiểm thử ngăn lộ vùng che → đối chiếu Vision → gỡ dần phụ thuộc → ký/notarize bản phát hành. Đối chiếu thêm `VERIFICATION.md`, `MASKS.md`, `QA.md` và `SETUP.md` trong mã nguồn.
