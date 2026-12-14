# Phạm vi và kiểm thử Stillframe

**Chưa phải bản thay thế hoàn toàn Screen Studio.** Đây là dự án độc lập dùng Native Shell (TSX), Swift và FFmpeg. Các kiểm thử tự động chạy trên Linux. Chưa có kết quả build, ký, cấp quyền hoặc quay thật trên macOS.

## Những gì có trong mã nguồn

| Nhóm | Chức năng | Bằng chứng và giới hạn |
| --- | --- | --- |
| Quay | Màn hình, cửa sổ, vùng chọn, 30/60 fps, đếm ngược, dừng trên thanh menu | Đã thử thao tác chọn nguồn với dữ liệu giả, kiểm tra tọa độ và tham số. Chưa thử ScreenCaptureKit trên Mac. |
| Âm thanh và webcam | Chọn thiết bị, âm thanh hệ thống, âm lượng riêng, webcam trong khung hình, đổi góc và hình dạng, lọc nhiễu và cân âm lượng tùy chọn | Đã dựng video bằng nguồn tổng hợp. Đồng bộ trong lúc quay thật, độ trễ và quyền phải thử tại máy. |
| Con trỏ và zoom | Tạo zoom từ cụm nhấp chuột, zoom thủ công, kích thước và độ mượt con trỏ, hiệu ứng nhấp | Đã thử dữ liệu chuyển động và dựng bằng FFmpeg. Lấy mẫu chuột có thể bỏ lỡ nhấp quá nhanh. Không ghi phím gõ. |
| Dựng | Chia, cắt bỏ hoặc giữ đoạn, đổi tốc độ, hoàn tác, nền màu và chuyển sắc, bo góc, viền, đổi tỷ lệ | Đã thử timeline và giao diện không cửa sổ. **Source** là video gốc, **Draft** là kết quả dựng lại, không phải xem trực tiếp mọi hiệu ứng. |
| Vùng che và đánh dấu | Che kín, làm mờ hoặc tô vùng hình trong một đoạn | Vùng theo tọa độ bản gốc, không tự nhận diện hay bám theo bí mật đang di chuyển. Cần xem lại tệp xuất. |
| Phụ đề | Thêm và sửa, nhập nội dung SRT, xuất SRT, chép lời cục bộ tùy chọn | Đã kiểm tra tiếng Việt và ánh xạ lại thời gian sau cắt. Chưa xác nhận chất lượng nhận dạng giọng nói với mô hình thực. |
| Dự án và xuất | Tự lưu, mở lại, MP4 H.264 hoặc HEVC, âm thanh AAC, ba mức chất lượng và GIF không tiếng | Đã giải mã tệp thật từ nguồn tổng hợp với cả hai codec, kiểm tra nhãn avc1/hvc1 và lỗi thiếu libx265. Chưa đo hiệu suất hay thời lượng tối đa ở 4K/60 fps. |

Không có dịch vụ chia sẻ qua đám mây hoặc bình luận qua link, quay màn hình iPhone/iPad qua USB, hiển thị phím gõ hay chỉnh sửa bằng cách xóa từ trong bản chép lời. Không có gói phát hành đã được Apple công chứng. Không dùng để quay dữ liệu nhạy cảm khi chưa kiểm tra phạm vi ghi.

Các mốc đối chiếu: [Zoom tự động](https://screen.studio/guide/auto-zoom), [webcam và micrô](https://screen.studio/guide/webcam-microphone), [định dạng xuất của Screen Studio](https://screen.studio/create/export-demo-mp4-gif-mac), [mẫu ScreenCaptureKit của Apple](https://developer.apple.com/documentation/screencapturekit/capturing-screen-content-in-macos).

## Kiểm thử lặp lại

Từ thư mục gốc, sau khi [chuẩn bị công cụ](SETUP.md):

```sh
bash scripts/check.sh --require-nsh
python3 -B tests/check-live-ui.py
```

- Lệnh thứ nhất chạy kiểm tra shell, Node, phụ đề, FFmpeg, đóng gói tài nguyên, tạo bundle NSH release và kiểm tra giao diện với nguồn giả. Khi có Swift, lệnh cũng phân tích cú pháp Swift và chạy `Capture/Tests/ContractTests.swift`. Không có Swift thì phần đó được ghi rõ là bỏ qua. Phân tích cú pháp không kiểm tra kiểu dữ liệu của API Apple.
- Lệnh thứ hai chạy giao diện NSH không cửa sổ qua dịch vụ nội bộ thật và FFmpeg. Mẫu 5 giây ở tốc độ 2× phải cho MP4 khoảng 2,50 giây. Không có quyền quay màn hình nào được yêu cầu.

## Kiểm thử thủ công trên Mac • chưa chạy

Dùng một cửa sổ thử nghiệm không có thông tin riêng tư. Ghi lại phiên bản macOS, chip, loại màn hình và thiết bị âm thanh khi báo lỗi.

- [ ] Chạy `bash scripts/setup.command`; xác nhận `codesign --verify --deep --strict build/Stillframe.app` thành công. Thử cả Finder và Terminal, lần lượt từng phiên.
- [ ] **Open demo** trước khi cấp quyền. Phát và tua video bằng AppKit, xem bản dựng và xuất. Nếu video không tải, kiểm tra phát HTTP nội bộ và hỗ trợ yêu cầu đọc theo byte, không tắt App Transport Security.
- [ ] **Load sources**. Từ chối quyền: không được quay. Cấp quyền có chủ đích rồi mở lại: chỉ liệt kê nguồn phù hợp. Chọn cửa sổ thực sự; kiểm tra tác vụ không tính gộp các cửa sổ khác.
- [ ] Thử **Display** và **Region**, gồm màn hình Retina hoặc màn phụ. Xác minh góc trái trên, tọa độ point, biên vùng cắt và con trỏ tại các góc. Hủy đếm ngược bằng Esc, xác nhận chưa tạo bản ghi.
- [ ] Quay 10 giây không mic và camera, rồi quay lại với mic, camera và âm thanh hệ thống. So sánh miệng, tiếng vỗ tay và hình ảnh. Kiểm tra quyền bị từ chối, trường hợp mất thiết bị và thao tác thu nhỏ cửa sổ.
- [ ] Lần lượt dừng bằng nút trong cửa sổ, **Dừng ghi** trên thanh menu và ⇧⌘2 nếu đăng ký thành công. Khi thoát lúc đang quay, kiểm tra hộp xác nhận. Đảm bảo không còn chỉ báo quay hoặc camera sau khi kết thúc.
- [ ] Chọn một đoạn bằng **In / Out**, cắt, tăng tốc, hoàn tác, chỉnh zoom, đổi nền, thêm phụ đề có dấu. Lưu bằng ⌘S, mở **Projects** bằng ⌘O và đọc lại. Kiểm tra bản gốc không bị thay đổi.
- [ ] Với nội dung thử nghiệm, che một vùng thuần màu, phóng quanh biên vùng, thay đổi tốc độ và cắt giữa chừng. Xem từng khung gần thời điểm bật/tắt vùng che. Luôn kiểm tra bản xuất, không suy luận từ khung chỉ dẫn trên video gốc.
- [ ] Thử các tùy chọn khung webcam, biên, lọc nhiễu và cân mức âm khi có nguồn thực. Nghe cả đoạn đầu và cuối, so với micrô gốc.
- [ ] Xuất MP4 bằng **H.264** và **HEVC** rồi mở bằng QuickTime Player. Kiểm tra audio, màu và chữ nhỏ ở từng cấu hình. Nếu máy không có `libx265`, phải có lỗi rõ ràng khi chọn HEVC, không có MP4 thay thế sai codec.
- [ ] So sánh **Draft** và MP4 với GIF dọc ở cùng thời điểm. Kiểm tra độ dài, phụ đề, hiệu ứng, âm thanh và tỷ lệ. GIF phải không có âm thanh. Thử hết chỗ trống trên ổ thử nghiệm, không dùng ổ hệ thống.
- [ ] Thoát hoàn toàn, mở lại, kiểm tra không còn phiên cũ giữ cổng 7462. Không gửi file dự án gốc, URL phát nội bộ hay nội dung màn hình trong báo lỗi nếu chưa rà soát.

### Kiểm tra tải thực tế và nhịp khung hình

- [ ] Dùng hai lần quay **10 phút** với cùng cửa sổ thử nghiệm, lần lượt chọn **30 fps** rồi **60 fps** trên màn hình hỗ trợ 60 Hz. Bật webcam, micrô và âm thanh hệ thống. Đầu, giữa, cuối mỗi lần đều cuộn liên tục, nhấp nhanh và vỗ tay trước camera. Xen một đoạn màn hình tĩnh 30 giây. Theo dõi CPU, bộ nhớ, ổ đĩa và khả năng mở lại dự án sau khi dừng.
- [ ] Trong đoạn chuyển động, đối chiếu thời gian giữa các khung với mục tiêu khoảng 33,3 ms và 16,7 ms. Ghi lại các khoảng nhảy bất thường, đoạn đứng hình, âm thanh bị ngắt hoặc trôi đồng bộ đến cuối bản ghi. Không suy ra số khung bị mất từ fps trung bình của toàn bản gốc vì ScreenCaptureKit có thể bỏ các khung trùng nhau khi màn hình tĩnh.
- [ ] Trong **Source** và **Draft**, kéo nhanh thanh thời gian qua lại ở giây đầu, điểm cắt, đổi tốc độ và giây cuối. Nhả chuột, bấm phát rồi tạm dừng. Hình, thời gian hiển thị và vị trí phát phải khớp, không kẹt ở khung cũ hoặc mất âm thanh.
- [ ] Xuất cùng đoạn chuyển động thành H.264 và HEVC ở 30/60 fps. Kiểm tra QuickTime có thể mở, tua tiến lùi và phát đến cuối. So sánh nhịp khung tệp xuất với lựa chọn xuất chứ không phải nhịp camera. Đối chiếu bằng lệnh dưới đây, thay đường dẫn bằng tệp MP4 thực:

```sh
ffprobe -v error -select_streams v:0 \
  -show_entries stream=codec_name,codec_tag_string,width,height,avg_frame_rate,duration,nb_frames \
  -of json "/đường/dẫn/video.mp4"
```

Mong đợi `h264` / `avc1` hoặc `hevc` / `hvc1`, nhịp khung đúng lựa chọn và thời lượng theo các đoạn còn giữ sau chỉnh tốc độ. [Tài liệu bộ mã hóa FFmpeg](https://ffmpeg.org/ffmpeg-codecs.html) và [quy ước định dạng của Apple](https://developer.apple.com/streaming/hls-authoring-specification-for-apple-devices.html) là nguồn tham khảo cho cấu hình. Gắn đúng nhãn không thay thế kiểm tra phát trên thiết bị thật.

## Kiểm thử mask bám chuyển động (0.3)

- `python3 -B tests/check-mask-motion.py` dựng bản ghi giả có cuộn dọc, di chuyển cả cửa sổ và che khuất. Đo độ lệch của vùng bám, kiểm tra báo mất dấu, giải mã video và so pixel đã được che. Cần OpenCV/NumPy trong Python đang chạy.
- Trên Mac: thử cuộn chậm và nhanh, kéo cửa sổ qua cạnh màn hình, thay đổi kích thước, hiện một khung có hai vùng gần giống nhau, rồi tiếp tục sau khi bị che. Xem bản xuất theo từng khung quanh điểm cắt, thay đổi tốc độ và trở lại sau khi mất dấu. Đừng dùng nội dung riêng tư ở bài thử.
- Kiểm tra riêng webcam, phụ đề và âm thanh. Mất dấu chỉ bảo vệ lớp hình màn hình của bản dựng, không tự che các lớp đó hoặc bản gốc. Đây là trình theo dõi hình ảnh có thể bám nhầm, không phải chứng nhận che dữ liệu.
