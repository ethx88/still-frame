# Stillframe: tiến độ theo giai đoạn

**Cập nhật: 31/12/2026, giờ Việt Nam. Mốc mã nguồn: 0.5.174 preview.**
Stillframe là ứng dụng quay màn hình và dựng video hướng tới macOS. Bản hiện tại là **mã nguồn thử nghiệm đã kiểm tra trên cloud Linux**, chưa phải bộ cài Mac. Các số liệu Linux dùng dữ liệu thử tổng hợp.

## Đã làm đến đâu?

### Phase 1 · Quay màn hình và dựng video (0.1–0.2)
- **Đã làm:** Viết giao diện Native Shell, bộ ghi Swift dùng ScreenCaptureKit, trình chỉnh sửa với cắt, đổi tốc độ, zoom, webcam, âm thanh, viền, hiệu ứng và xuất MP4 H.264/HEVC hoặc GIF.
- **Đã kiểm chứng:** Chỉnh sửa và xuất video mẫu chạy trên Linux. Phần xin quyền và ghi từ nguồn thật chỉ mới có mã; Linux không xác minh được.
- **Còn lại:** Kiểm tra ghi màn hình, webcam, mic và âm thanh hệ thống cùng lúc trên macOS; đo lệch đồng bộ khi quay dài.

### Phase 2 · Mask bám theo chuyển động (0.3)
- **Đã làm:** Tách **Highlight** và **Sensitive**. Sensitive có che đặc hoặc làm mờ với mức điều chỉnh. Vùng che theo nội dung trong video đã ghi khi cuộn hoặc kéo cửa sổ. Nếu mất dấu, Highlight ẩn, còn Sensitive che toàn bộ lớp hình màn hình trong đoạn không chắc chắn.
- **Đã kiểm chứng:** Bài thử cuộn, kéo và che khuất dài 165 khung; xem trước và xuất video đã áp dụng mask.
- **Còn lại:** Kiểm tra video đổi tỷ lệ, vùng bị cắt ở mép màn hình, nhiều cửa sổ giống nhau và video có nhịp khung không đều. Che dự phòng không bảo vệ webcam, phụ đề, âm thanh hay file gốc. Làm mờ không thay cho che đặc khi cần giấu thông tin.

### Phase 3 · Theo dõi bằng Swift và kiểm tra an toàn khi xuất (0.4–0.5.3)
- **Đã làm:** 0.4 thử Apple Vision; 0.5 dùng bộ bám Swift mặc định, không cần OpenCV/NumPy để chạy tracker. FFmpeg vẫn đọc và dựng video. 0.5.1 từ chối bám hoặc xuất mask khi video có metadata xoay/lật chưa chuẩn hóa và giữ nguyên file xuất cũ nếu lỗi. 0.5.2 cải thiện bám nhanh; 0.5.3 đối chiếu thêm với điểm ảnh gốc riêng cho video ngang 1.920 × 1.080.
- **Đã kiểm chứng:** Với 0.5.3, 18 biến thể quay thử 1080p/60, mỗi biến thể 108 khung, không lộ dấu thử; số khung phải che dự phòng trong ca khó giảm từ 64 xuống 14. Luồng Native Shell → bridge → Swift → MP4 và bộ kiểm thử Linux đều đạt. Bài đo riêng giữ đủ 120/120 khung chuyển động gốc ở 60 fps, đúng mốc thời gian.
- **Quyết định cần giữ:** Đã loại hai bản thử trung gian: một bản bám nhầm vùng giống hệt khi video nén; bản khác làm lỗi kiểm thử editor ở 960 × 540. Chỉ 0.5.3 được chọn làm mốc. Không nới điều kiện bám chỉ để giảm che dự phòng. Apple Vision, AppKit và ghi hình thật vẫn chưa được xác minh. Xem [nợ kỹ thuật native](NO-KY-THUAT-NATIVE.md) để biết các hướng đã cân nhắc; tài liệu đó phản ánh mốc 0.3.

## Việc cần làm tiếp

### Phase 4 · Độ mượt với video dài — ưu tiên hiện tại, làm được trên cloud

**Tiêu chí nhẹ và nhanh:** đo bản mới và bản gần nhất trên cùng máy, cùng video, lặp lại và lấy trung vị. Đo riêng xử lý mask, xem trước và xuất. Ghi CPU và đỉnh RAM ngoài thời gian chờ; không đánh đổi vùng che an toàn hoặc độ đều khung hình lấy tốc độ. Chỉ số Linux không đại diện cho độ mượt khi quay trên macOS.

**Đã làm ở 0.5.4:** Đọc từng khung giải mã thẳng vào một vùng nhớ và bỏ phần đệm thừa trong luồng 1080p; không đổi cách bám mask. Kiểm thử trên cùng video mô phỏng 1080p/60 dài 60 giây, ba lượt mỗi bản: trung vị xử lý mask giảm từ **16,94 xuống 9,73 giây**, CPU từ **42,31 xuống 33,87 giây CPU**, đỉnh RAM từng tiến trình từ khoảng **156 xuống 146 MiB**. Tọa độ và các đoạn mất dấu giống hệt 0.5.3. Đây là số của **bộ bám mask trên Linux**, không phải RAM toàn ứng dụng, tốc độ xuất hay tốc độ ghi trên Mac.

**17:02, 13/12 — đo vùng mask ở cuối dự án:** Trên cùng dạng video thử 1080p/60, mask từ phút 9 đến phút 10 mất **68,36 giây** trên cloud Linux (một lượt), dùng **139,13 giây CPU** và đạt đỉnh khoảng **148 MiB** ở một tiến trình. Kết quả vẫn có 2.337 điểm bám và 7,7 giây mất dấu. Đây là dấu hiệu thời gian phụ thuộc nhiều vào đoạn video ở trước mask. Thử riêng bộ giải mã: tua gần đoạn cần đọc cho ra cùng nội dung ở cả 3.600 khung thu nhỏ cuối video, và trùng cả mốc thời gian ở ca video nhịp khung thay đổi ngắn. Đây là thử nghiệm giải mã, chưa đổi đường xử lý đang phát hành. Trước khi tích hợp, cần kiểm tra khung đủ độ phân giải, nguồn có thời điểm bắt đầu khác 0 và đầu ra mask.

**17:32, 13/12 — bài thử tua qua khoảng trống giữa hai khung:** Tạo video có một khung ở 534,90 giây được giữ đến khi có khung mới ở 540,12 giây. Tại mép mask 540 giây, thử nghiệm tua bỏ phần đọc trước cho sai cả 6 khung nếu nguồn bắt đầu ở 0; với video bắt đầu ở 8,25 giây và container ở 7 giây, thử nghiệm không trả khung. Bản 0.5.4 đang dùng vẫn bám đúng và che đặc đủ 6 khung trong cả hai ca. Thử giữ lại các khung trước điểm tua cho kết quả bằng cách đọc tuần tự trên hai ca này, nhưng chưa phải bản sửa. Đã thêm hồi quy cho bộ bám Swift và MP4 vào bộ kiểm thử; đầu ra tối ưu chỉ được chốt khi chạy qua toàn bộ ca và không khớp sai mốc thời gian.

**18:02, 13/12 — thử đọc gần điểm mask mà vẫn giữ khung trước đó:** Bản thử nội bộ chỉ tua với video H.264 trong MP4/MOV có mốc thời gian bắt đầu bằng 0 đã xác minh. Nếu nguồn lệch mốc hoặc không tìm được khung trước điểm tua, vẫn đọc tuần tự. Hai ca video thưa khung đều che đúng khi xuất; ca lệch mốc xác nhận không bật tua. Ca video nhịp khung thay đổi 1080p cho kết quả khớp từng byte và mốc thời gian ở cả khung gốc lẫn khung thu nhỏ (120 khung). Một lượt so sánh trên cùng video tổng hợp 10 phút: bám mask 60 giây cuối mất 72,59 giây ở bản hiện tại và 11,33 giây ở bản thử, với kết quả bám trùng khớp. Cần đo lặp và thử thêm các nguồn có cấu trúc khung bất thường trước khi bật. Chưa bật tính năng trong 0.5.4.

**18:30, 13/12 — kiểm tra điểm tua gần nhóm khung phụ thuộc:** Với hai video H.264 tổng hợp có B-frame, cả kiểu nhóm khung mở lẫn đóng đều cho 24 khung trùng từng byte và mốc thời gian ở điểm tua và sau 5 giây. Nếu yêu cầu 3 khung trước điểm tua, cả hai đều trả sai 3 khung đầu. Không dùng cách tua này để truy ngược trước mốc đã xác minh; chưa có bằng chứng cho mọi kiểu tệp. Bản phát hành vẫn đọc tuần tự.

**18:32, 13/12 — bỏ lượt giải mã lặp cho mask ở cuối video:** 0.5.5 dùng một lượt đọc tuần tự nếu vùng mask bắt đầu từ giây 20 trở đi và khung tham chiếu nằm trong sáu khung đầu sau mép vùng. Chỉ giữ tối đa sáu khung tới khi gặp khung tham chiếu; không tua và không đổi đồng hồ nguồn. Với dự án 90 giây ở 1080p/60, mask 6 giây ở giây 72 qua ba lượt mỗi bản: trung vị **9,86 → 6,92 giây**, CPU **19,07 → 14,39 giây CPU**, RAM đỉnh từng tiến trình **143 → 146 MiB**. Trong một lượt so trên cùng dự án 10 phút, mask trong phút cuối giảm **74,68 → 36,16 giây**, CPU **152,41 → 84,16 giây CPU** và RAM đỉnh khoảng **148 MiB** ở cả hai bản. Các điểm bám và đoạn mất dấu giống hệt. Ca video thưa khung và lệch mốc vẫn che đúng. Nếu khung tham chiếu ở xa hơn, vẫn giữ hai lượt đọc.

**19:02, 13/12 — mask qua điểm cắt và đổi tốc độ trên video thiếu khung:** Tạo video nhịp khung thay đổi bằng cách bỏ 9 trên 108 khung, rồi cho bộ bám Swift theo vùng khi cửa sổ di chuyển, vùng bị khuất và xuất hiện bản sao. Hai kịch bản cắt sát đoạn mất dấu, có đổi tốc độ, đều đạt khi xuất ở 30 và 60 fps: **179 khung giải mã có mốc thời gian chính xác, không khung nào lộ dấu thử**. Bản đối chứng không mask để lộ dấu ở 169 khung. Đã đưa bài thử vào bộ hồi quy; không đổi mã chạy của 0.5.5. Đây là thử nghiệm che đặc, không chứng nhận độ mờ là biện pháp che dữ liệu.

**19:24, 13/12 — đo đồng bộ từ nội dung thật của file xuất:** Đã thêm bài kiểm thử dùng chớp màu cho màn hình và webcam, âm thử riêng cho mic và tiếng hệ thống. Qua cắt và đổi tốc độ 1×, 2×, 0,5×, ở 30 và 60 fps, chớp màu xuất hiện đúng các mốc; âm ở mốc đầu đúng, hai mốc sau sớm khoảng 10 và 30 ms theo phép đo từng 10 ms. Dấu trong đoạn đã cắt không xuất hiện. Dời thời điểm bắt đầu webcam 250 ms và mic 125 ms vẫn cho cùng kết quả. Đây là file mẫu tổng hợp H.264/AAC trên Linux, không phải chứng nhận đồng bộ khi quay dài trên Mac. Không đổi mã chạy hay ZIP 0.5.5.

**19:32, 13/12 — tìm điểm chậm khi tạo bản xem trước ở cuối video dài:** Cùng video thử 1080p/60 dài 10 phút, dựng hai đoạn 6 giây với cùng cài đặt draft 960 × 540/30 fps. Sau ba lượt xen kẽ, đoạn bắt đầu ở giây 12 mất **1,22 giây**, đoạn ở giây 552 mất **18,78 giây**; CPU **4,49 → 96,40 giây CPU**, đỉnh RAM từng tiến trình khoảng **210–211 MiB**. Cả sáu file có đủ 180 khung đúng mốc. Kiểm tra riêng đường đọc nội bộ: 96 yêu cầu 256 KiB trả đúng từng byte, trung vị **1,05 ms**; 12 lần FFmpeg tua qua đường đó đều cho cùng khung với đọc trực tiếp. Các mốc này chỉ đo trên Linux, không phải độ trễ tua AppKit. Bằng chứng ưu tiên giảm đọc trước khi dựng draft hơn là đổi đường truyền nội bộ. Đã lưu lệnh đo; không đổi mã chạy hay ZIP 0.5.5.

**20:02, 13/12 — bản thử bỏ phần đọc thừa khi tạo draft:** Bản thử tách riêng, chỉ dùng cho draft một đoạn cắt bắt đầu muộn, nguồn H.264 MP4/MOV bắt đầu ở mốc 0, không có âm thanh, webcam hay mask. Trên cùng ca video 10 phút ở trên, ba lượt xen kẽ cho trung vị **18,19 → 0,94 giây**, CPU **94,62 → 3,18 giây CPU**, đỉnh RAM từng tiến trình khoảng **210 → 211 MiB**. Cả 180 khung giải mã trong từng lượt trùng từng điểm ảnh và mốc thời gian. Sáu ca VFR với nhóm khung mở/đóng qua mốc cắt và đổi tốc độ cũng trùng; ca giữ khung hơn 5 giây trả đúng sáu khung. Nguồn bắt đầu trễ và dự án có mask không dùng đường thử. Chưa bật trong bản phát hành: cần kiểm tra điểm bắt đầu giải mã và tự quay về đường đọc tuần tự nếu nguồn không đủ điều kiện hoặc bị lỗi. Chưa có số đo trên Mac.

**20:32, 13/12 — kiểm thử đường quay về khi tua nhanh thất bại:** Trong bản thử, nếu FFmpeg lỗi hoặc file tạm không hợp lệ, Stillframe bỏ file tạm rồi đọc tuần tự đúng một lần. Nếu cả hai lượt lỗi, bản cũ giữ nguyên; nếu hủy thì không thử lại. Năm ca lỗi mô phỏng đều đạt ở bộ dựng, gồm cả file MP4 mở được nhưng thiếu khung: không công bố file dở, và ca thử lại thành công cho đúng nội dung và mốc thời gian như bản đọc tuần tự. Chưa đủ để bật trong 0.5.5: vẫn phải xác nhận điểm bắt đầu giải mã đáng tin cậy ngay cả khi FFmpeg không báo lỗi.

**21:02, 13/12 — xác nhận điểm bắt đầu giải mã trước khi tua nhanh:** Bản thử chỉ tua khi tìm được khung H.264 có thể giải mã độc lập và lượt giải mã thử trả đúng mốc của khung đó. Nếu không xác nhận được thì đọc tuần tự ngay. Trong 11 ca đối chiếu, cả khung hình và mốc thời gian đều trùng bản đọc tuần tự; các ca có nhóm khung mở không có điểm độc lập gần đó, video giữ khung hơn 5 giây, nguồn trễ, mask, webcam và âm thanh đều đi qua đường cũ. Ca mô phỏng bộ giải mã trả sai mốc cũng dùng đường cũ. Sau khi thêm kiểm tra, ba lượt đo ca video 10 phút ở trên có trung vị **18,98 → 1,21 giây** và cả 180 khung mỗi lượt vẫn trùng từng điểm ảnh và mốc thời gian. CPU **98,02 → 3,46 giây CPU**, đỉnh RAM từng tiến trình **209 → 206 MiB**. Bản phát hành 0.5.5 chưa đổi; bước tiếp theo là thử trực tiếp qua luồng tạo bản xem trước và xác nhận lỗi không đưa file dở ra giao diện.

**21:32, 13/12 — kiểm thử nút tạo bản xem trước và bản nháp lỗi thời:** Trong bản thử, chỉ tác vụ xem trước mới được phép tua nhanh; xuất MP4 thủ công ở chất lượng Draft vẫn dùng cách đọc cũ. Bài thử giữ lần dựng A khi file tạm chưa hoàn chỉnh rồi lưu mask nhạy cảm vào bản B. Ứng dụng chỉ cho một lần dựng chạy, nên yêu cầu B chờ A bị loại; file và đường dẫn A không được công bố. Khi dựng B lỗi, bản A không hiện dưới chỉnh sửa B; khi dựng lại, kiểm tra pixel xác nhận dấu thử đã được che. Nhấn nút tạo bản xem trước trong giao diện giả lập cũng báo sẵn sàng sau đúng một lần đọc lại. Đã kiểm tra trên Linux, chưa chạy AppKit; ZIP 0.5.5 chưa đổi. Tiếp theo xét đóng gói bản mã nguồn 0.5.6 sau khi chạy các kiểm tra phát hành.

**22:02, 13/12 — 0.5.6 preview, bật tua nhanh có kiểm tra cho bản xem trước đủ điều kiện:** Đo lại đoạn sáu giây bắt đầu ở giây 552 của video tổng hợp 1080p/60 dài 10 phút. Qua ba lượt đối chiếu với tùy chọn tắt, trung vị **19,51 → 1,39 giây**, CPU **101,33 → 3,91 giây CPU**, đỉnh RAM từng tiến trình **209 → 206 MiB**. Cả 180 khung mỗi lượt trùng từng điểm ảnh và mốc thời gian. Chỉ áp dụng khi tạo preview một đoạn cắt muộn, nguồn H.264 đúng mốc và không có âm thanh, webcam hay mask. Nếu tìm điểm tua hoặc kiểm tra đầu ra không đạt, dùng đường đọc cũ; thao tác xuất video không đổi. Có thể tắt bằng `STILLFRAME_FAST_DRAFT=0`. Đây là mã nguồn đã kiểm tra trên Linux, chưa phải bộ cài hay xác nhận chạy thực tế trên Mac.

**22:32, 13/12 — đo phần chưa tăng tốc trong 0.5.6:** Trên cùng nguồn màn hình tổng hợp 1080p/60 dài 10 phút, tắt tua nhanh để so các bản xem trước 6 giây. Ở đầu video, một lượt đo cho **1,85 giây** nếu chỉ có màn hình và **3,05 giây** khi có tiếng hệ thống, mic, webcam và che đặc. Ở giây 552, trung vị hai lượt là **22,20 giây** chỉ màn hình, **21,36 giây** với tiếng hệ thống + mic, **22,86 giây** với webcam, **20,98 giây** với che đặc và **24,45 giây** khi có đủ các lớp. Mọi đầu ra đều có đủ 180 khung đúng mốc; ca đủ lớp đạt đỉnh khoảng **257 MiB** cho một tiến trình. Số lượt còn ít, không dùng khác biệt nhỏ để kết luận lớp nào tốn CPU hơn. Chi phí đọc trước vẫn lớn ngay cả khi không thêm lớp nào. Tiếp theo thử tách đường đọc hình màn hình khỏi âm thanh (giữ cách đọc âm thanh hiện tại), đối chiếu khung và nội dung PCM trước khi cân nhắc bật. Không đổi mã chạy hay ZIP 0.5.6.

**23:02, 13/12 — bản thử tăng tốc xem trước có tiếng hệ thống và mic:** Tách phần đọc hình khỏi phần đọc âm; chỉ tua phần hình, âm thanh vẫn đi theo đường đọc tuần tự. Với đoạn 6 giây tại giây 552, ba lượt đo xen kẽ cùng video tổng hợp 1080p/60 dài 10 phút: **21,31 → 3,00 giây**, CPU **101,77 → 6,27 giây CPU**, đỉnh RAM từng tiến trình **213 → 220 MiB**. 180 khung hình, nội dung PCM sau giải mã và mốc thời gian đều trùng bản đọc cũ. Bảy ca ngắn cũng trùng với video thiếu khung, đoạn đổi tốc độ, tiếng hệ thống bắt đầu muộn và mic vào sau. Chưa bật trong 0.5.6; cần kiểm thử lỗi từ nút xem trước và các đường không đủ điều kiện. Webcam và mask vẫn đi đường cũ. Chưa chạy trên macOS.

**23:32, 13/12 — kiểm thử bản xem trước có âm thanh khi lỗi:** Bộ dựng bản thử kiểm tra riêng thời lượng tiếng, không dựa vào thời lượng cả file MP4. Một file giữ đủ khung hình nhưng chỉ còn 0,42 giây tiếng trong đoạn 1,6 giây đã bị loại; sau đúng một lượt đọc tuần tự, mẫu tiếng và hình giải mã trùng bản đối chứng. Nút tạo bản xem trước trong giao diện giả lập đã đi qua đường xử lý lỗi này ở ca bộ mã hóa dừng giữa chừng. Khi hủy ở bộ dựng, không tự chạy lại. Đối chứng có webcam, mask và xuất thủ công vẫn không bật tua nhanh; dự án mới có mask không nhận bản xem trước cũ. Chỉ thử trên Linux; ZIP 0.5.6 giữ nguyên. Bước kế tiếp là đo lại bản đã kiểm tra thời lượng và xét đóng gói mã nguồn mới.

**00:02, 14/12 — 0.5.7 preview, tăng tốc bản xem trước có tiếng hệ thống và mic:** Đo lại bản đã bật kiểm tra âm thanh: cùng đoạn 6 giây bắt đầu tại giây 552 của video tổng hợp 1080p/60, qua ba lượt xen kẽ **19,51 → 2,78 giây**, CPU **98,30 → 5,98 giây CPU**, đỉnh RAM từng tiến trình **211 → 219 MiB**. Trùng 180 khung hình, nội dung âm thanh giải mã và các mốc thời gian. Bản xem trước chỉ tua phần hình khi nguồn H.264 đủ điều kiện; phần đọc tiếng giữ nguyên. Thiếu hình hoặc tiếng thì thử lại đúng một lần theo cách cũ. Webcam, mask và xuất thủ công không đổi. Có thể tắt riêng với dự án có âm thanh bằng `STILLFRAME_FAST_DRAFT_AUDIO=0` hoặc tắt hết bằng `STILLFRAME_FAST_DRAFT=0`. Đây là mã nguồn thử đã kiểm tra trên Linux, chưa xác minh chạy trên Mac.

**00:32, 14/12 — bản thử tăng tốc xem trước có webcam:** Chỉ tua đường hình màn hình, vẫn đọc webcam và âm thanh tuần tự. Với đoạn 6 giây từ giây 552 của video thử 10 phút có webcam, mic và tiếng hệ thống: ba lượt xen kẽ cho trung vị **20,77 → 5,26 giây**; CPU **101,51 → 14,07 giây CPU**, đỉnh RAM từng tiến trình **248 → 251 MiB**. Cả 180 khung sau ghép và mẫu tiếng giải mã trùng từng byte và đúng mốc. Chín ca ngắn kiểm tra thêm webcam nhịp khung không đều, bắt đầu trễ 250 ms, khung tròn/viền, tự tránh điểm nhấp, đổi tốc độ và cả đường không tua nếu có mask. Chưa bật trong 0.5.7. Tiếp theo kiểm thử lỗi từ nút xem trước với webcam và xác nhận luồng xuất không đổi; vẫn chưa kiểm tra trên Mac.

**01:02, 14/12 — kiểm thử lỗi xem trước có webcam từ giao diện:** Trên Linux, dùng nút Render preview của giao diện giả lập nối với bridge thật. Khi lượt tua nhanh lỗi, giao diện chỉ báo sẵn sàng sau đúng một lần đọc tuần tự; toàn bộ khung hình giải mã ở đúng kích thước mặc định của nút và tiếng trùng bản đối chứng, có dấu thử riêng ở vùng webcam. Bridge cũng loại MP4 đủ khung nhưng thiếu tiếng, không công bố bản cũ sau khi thêm mask nhạy cảm, và bản có mask hoặc xuất Draft thủ công không tua. Đây vẫn là bản thử, chưa đổi ZIP 0.5.7 hay kiểm tra trên Mac. Bước kế tiếp: mốc 0.5.8 tách riêng, xác minh tùy chọn tắt webcam, chạy lại đo A/B và bộ kiểm tra phát hành trước khi đóng ZIP.

**01:32, 14/12 — 0.5.8 preview, bật tua có kiểm tra cho bản xem trước có webcam:** Cùng đoạn 6 giây bắt đầu ở giây 552 của video thử 1080p/60 dài 10 phút có mic, webcam và tiếng hệ thống. Trong lượt xác minh phát hành, ba cặp xen kẽ có trung vị **107,86 → 25,10 giây**, CPU **301,81 → 30,80 giây CPU**, đỉnh RAM một tiến trình **245 → 252 MiB**. Máy cloud ở lượt này chậm hơn lượt thử trước ở cả hai nhánh; chỉ so hai nhánh trong cùng lượt. Toàn bộ 180 khung, 2.310.144 byte âm thanh giải mã và các mốc thời gian trùng khớp. Kiểm tra riêng nút xem trước và phục hồi khi thiếu tiếng, 11 ca ngắn gồm webcam đến trễ, nhịp khung không đều, chế độ tắt và mask. Có thể tắt tua riêng với dự án có webcam bằng `STILLFRAME_FAST_DRAFT_CAMERA=0`; tùy chọn tắt theo tiếng và tắt toàn bộ giữ nguyên. Không thay đổi xuất thủ công hay đường mask. Mã nguồn thử xác minh trên Linux; chưa đo độ mượt khi quay trên Mac. Việc tiếp theo: chạy bài mask nhạy cảm với cửa sổ dịch chuyển nhanh trên nguồn 1080p nhịp khung không đều và mốc video khác 0.

**02:02, 14/12 — bản thử sửa lỗi bám mask khi luồng hình bắt đầu muộn:** Video thử 1920×1080 gồm 99 khung, có khung bị bỏ khi cuộn và kéo nhanh, vật che và mục tiêu giống hệt ở gần. Trên ca có luồng hình bắt đầu ở 350 ms, 0.5.8 từ chối vùng che đến đúng cuối video vì tệp báo độ dài luồng thay vì mốc kết thúc. Bản thử phân biệt hai giá trị này, vẫn từ chối vùng thực sự kéo quá cuối. Ở hai mốc 350 và 375 ms, xuất hai kiểu cắt/đổi tốc độ ở 30/60 fps: **358 khung, không lộ dấu thử**, tất cả khoảng mất dấu được che đen và không lệch mốc xuất. Đối chứng không mask nhìn thấy dấu ở 336 khung. Vẫn có thêm ba khoảng mất dấu ở đoạn chuyển động rõ trong mỗi ca (13 khung theo đồng hồ 60 fps), nên chưa kết luận bám liên tục. ZIP 0.5.8 không đổi. Bước tiếp theo: xác minh qua nút Track Mask trong editor và đo nguyên nhân các lần che dự phòng; không giảm mức che nếu bài thử còn lộ dấu. Chưa thử trên Mac.

**02:32, 14/12 — 0.5.9 preview, xác minh lỗi mốc cuối từ nút bám mask:** Bấm Track motion trên cùng video tổng hợp 1080p bắt đầu muộn. Bản cũ hiện lỗi và không lưu đường bám. Bản sửa lưu đường bám và xuất MP4; hai ca có và không có tiếng bắt đầu ở mốc 0 đều cho 40 khung đúng mốc, không lộ dấu thử (đối chứng hiện dấu ở 37/40 khung mỗi ca). Ca có tiếng báo độ dài tệp đã gồm khoảng trễ hình: không cộng trễ hai lần, vùng che quá cuối 150 ms vẫn bị từ chối. Không đổi ngưỡng mất dấu; ca cuộn/kéo có thể vẫn che đen dự phòng. Mã nguồn kiểm thử trên Linux, chưa kiểm tra trên Mac. Tiếp theo: đo các đoạn mất dấu sớm trong 1080p nhịp khung không đều, cả Highlight và Sensitive, giữ bài đối chứng.

**03:02, 14/12 — tìm nguyên nhân che đen dư khi bỏ khung:** Đối chiếu điểm bám Swift với mốc khung giải mã ở cả hai nguồn thử 1080p bắt đầu muộn. Mỗi ca có bốn lần ứng viên chỉ có một kết quả mạnh nhưng bị bỏ: sau một khung bị thiếu, hình mới dịch 17,8–19,2% chiều ảnh, vượt ngưỡng cho một khung 15%. Ba lần tạo ra khoảng ngắt trong phần vẫn thấy mục tiêu; lần còn lại sát đoạn che khuất. Khi che khuất hoặc có hai mục tiêu giống nhau, bộ so khớp đã loại từ bước sớm hơn, không phải do ngưỡng di chuyển. Bài Highlight qua cắt/đổi tốc độ ở 60 fps hiện viền ở 41/80 khung, viền không xuất hiện trong các khung dự kiến mất dấu và không làm đen nền. Không đổi thuật toán hay ZIP 0.5.9. Tiếp theo: thử dùng mốc khung giải mã để nhận diện đúng một khung thiếu; không nới ngưỡng chung hoặc bỏ lớp che khi chưa chứng minh được. Chưa kiểm chứng trên Mac.

**03:32, 14/12 — bản thử bám tiếp khi xác nhận thiếu đúng một khung:** Chỉ dùng nhánh thử nếu mốc giải mã xác nhận đúng một khung thiếu, hình đệm đúng là bản lặp và hai khung mới liên tiếp có vị trí mạnh, không có ứng viên cạnh tranh đáng kể. Hai ca 1080p bắt đầu muộn đều giảm từ **30 xuống 15 khung mất dấu** trên đồng hồ nguồn 60 fps; **358 khung xuất thử không lộ dấu nhạy cảm**, có bài đối chứng. Highlight hiện đúng thêm từ 41 lên 64/80 khung ở cùng đoạn dựng, vẫn ẩn khi mất dấu. Video đều khung có hình thực sự lặp giữ nguyên đường bám và khoảng mất dấu. Bản thử dùng dữ liệu mốc khung riêng do bài kiểm thử tạo, chưa tích hợp khi người dùng mở video; ZIP 0.5.9 không đổi. Tiếp theo: thử lấy mốc ngay lúc giải mã, đo chi phí và kiểm tra thêm đoạn che khuất lẫn mục tiêu giống hệt. Nếu không xác nhận được mốc thì giữ cách cũ. Chưa thử trên Mac.

**04:02, 14/12 — thử lấy mốc trong cùng lượt giải mã:** Bản thử lấy mốc khung gốc từ bộ giải mã, không cần file mốc do bộ test cấp hay giải mã lại cả video. 16 khung đầu vào của bộ bám trùng từng byte khi bật/tắt nhánh lấy mốc. Hai nguồn 1080p bỏ khung vẫn giảm **30 xuống 15 khung mất dấu** mỗi ca, 358 khung xuất không lộ dấu; nguồn đều khung có hình lặp không thay đổi. Khi công cụ không hỗ trợ hoặc trả thiếu mốc, kết quả bám trùng bản cũ. Trên ca bám 6 giây ở cuối video 1080p/60 dài một phút, ba lượt xen kẽ cho trung vị **18,57 → 18,25 giây**, CPU **24,05 → 26,78 giây CPU**, đỉnh RAM một tiến trình **146,1 → 146,2 MiB**. Chưa kết luận không tốn thêm: CPU ở lượt này tăng khoảng 11%. Chưa bật trong 0.5.9; tiếp theo thử bỏ qua nguồn đều khung, đo lại tải CPU và thêm ca mục tiêu giống hệt thay thế khi đúng lúc bỏ khung. Chưa thử trên Mac.

**04:32, 14/12 — loại bản thử bám tiếp sau khung rớt:** Trên video tổng hợp 1080p, ngay sau đúng một khung thiếu, vùng nhạy cảm vẫn ở chỗ cũ nhưng đổi hình thức, còn một vùng giống hệt mẫu hiện ở vị trí mới. Bản thử theo nhầm vùng mới và để lộ dấu thử ở cả 4 khung kiểm tra. Cách đang dùng trong 0.5.9 che đen đủ 4 khung và không lộ dấu trong ca này. Vì mốc khung chỉ chứng minh có khung bị thiếu, không chứng minh hai vùng là cùng một đối tượng, **không phát hành nhánh thử**; giữ nguyên ZIP 0.5.9 và luật che dự phòng. Lưu ca này thành bài hồi quy bắt buộc cho các thay đổi bám trong tương lai. Bước tiếp theo: ưu tiên giảm chi phí giải mã hoặc đo hiệu năng, không đổi luật tin cậy cho đến khi có cách xác nhận đối tượng tốt hơn. Chưa kiểm thử trên Mac.

**Bàn giao theo ưu tiên mới (04:51, 14/12):** Giữ mask 0.5.9 như hiện tại, kể cả cách che đen dự phòng. Phần bám và độ mượt khi quay/cắt trên macOS chưa được kiểm chứng trên Mac và để lại cho giai đoạn kiểm thử native. Chỉ giữ các bài hồi quy che nội dung; không tiếp tục tối ưu bộ bám trên cloud. Ưu tiên làm bản xem trước, dựng video và timeline nhẹ hơn trên dữ liệu tổng hợp.

**05:02, 14/12 — đo xem trước có webcam quanh ngưỡng tua:** Cùng đoạn 2 giây có webcam, mic và tiếng hệ thống, xuất nháp 640×360/30. Năm cặp xen kẽ mỗi ca, trung vị đường tuần tự → có tua: nguồn 360p/30 ở giây 20,2 **2,72 → 3,20 giây** (CPU **2,99 → 3,42**); ở giây 54 **4,55 → 4,34 giây**. Nguồn 1080p/60 ở giây 20,2 **6,23 → 4,38 giây**, ở giây 54 **12,46 → 5,51 giây**. Cả 60 khung, tiếng giải mã và mốc A/V trùng trong mọi cặp. Tua nhanh có lợi rõ với nguồn nặng nhưng không phải mọi clip; chưa đổi mã. Bước tiếp theo: đo thêm mốc 28–40 giây ở 360p/30 rồi thử bỏ lượt xác minh tua khi chi phí lớn hơn phần tiết kiệm. Không đổi mask hay xuất thủ công; chưa đo trên Mac.

**05:32, 14/12 — không đổi ngưỡng tua cho clip nhẹ:** Thử 360p/30 với webcam ở các mốc 28, 34 và 40 giây. Trung vị đọc tuần tự → có tua lần lượt **3,32 → 2,87**, **3,45 → 4,00**, **4,44 → 4,40 giây**, nên không có một mốc chuyển rõ. Bản thử bỏ tua trước giây 24 (chỉ 360p/30 có webcam đang hiện) không thắng ổn định: tại giây 20,2, hai đợt so bản cũ → bản thử là **2,86 → 3,62** và **3,21 → 3,23 giây**; mốc 23,8 gần như không đổi. Xác minh đường thử thực sự bỏ lượt kiểm tra tua, còn 1080p vẫn dùng cách cũ; hình, tiếng và mốc thời gian của mọi cặp trùng. Không bật bản thử. Tiếp theo: đo phép tính đổi thời gian nguồn ↔ thời gian dựng khi tua qua nhiều điểm cắt, xét lập chỉ mục để giảm công việc lúc kéo timeline. Không đổi mask; chưa đo trên Mac.

**06:02, 14/12 — bản thử giảm phép tính tua timeline nhiều đoạn:** Lập sẵn bảng đổi thời gian nguồn ↔ bản dựng khi có ít nhất 64 đoạn, thay vì duyệt dần mỗi lần playhead đổi. Timeline ngắn giữ cách cũ. Năm lượt xen kẽ trên Linux, 250.000 phép đổi mốc với 512 đoạn: trung vị **211,53 → 37,52 ms**, thêm khoảng **4 KiB** cho bảng. Với 128 đoạn: **51,39 → 27,57 ms**. So từng kết quả ở các ranh giới cắt/mốc cuối và thời gian ngẫu nhiên qua hơn 210.000 phép; kết quả trùng. Đây là số đo phép tính, không phải thời gian chờ cả trình phát. Không đổi bộ xuất hay mask; chưa đổi ZIP 0.5.9. Tiếp theo: chạy dự án nhiều đoạn qua bridge và bản xem trước thật, kiểm tra việc tạo lại bảng sau sửa/hoàn tác. Chưa thử trên Mac.

**06:32, 14/12 — kiểm tra timeline 96 đoạn với bản xem trước thật:** Dự án tổng hợp 96 đoạn đi qua giao diện NSH, bridge xác thực và FFmpeg. Các mốc tua, đổi tốc độ và hoàn tác trên UI đạt. Khi đối chiếu từng khung hình, bài thử phát hiện lỗi có sẵn trong bộ dựng: ở tốc độ 1×, 15/576 khung ngay mép cắt mang màu sai, trong đó 4 khung thuộc phần đã cắt; mốc phát 30 fps vẫn đều. Ca 2× đạt 288/288. Bản thử cô lập so mốc nguyên theo microgiây ở mép cắt cho kết quả đúng 576/576 khung ở bản render trực tiếp và giữ nguyên 288/288 khung ở 2×. Chưa gộp hoặc phát hành; giữ ZIP 0.5.9 và không đổi mask. Tiếp theo: tách nguyên nhân sai ở bước chọn khung và bước đổi mốc, kiểm tra video 24/30/60 fps, mốc cắt lẻ, tốc độ hỗn hợp, webcam và tiếng trước khi chốt. Chưa thử trên Mac.

**Xác nhận thêm cùng lượt:** Bản 0.5.9 và bản thử chỉ đổi cách tra timeline cho video giải mã trùng từng khung ở cả 1× và 2×, gồm lỗi 1× đã nêu. Bản sửa bộ dựng cho đúng 576/576 khung xem trước qua bridge; bản xuất 2× giữ nguyên từng khung. Thử tách thay đổi: cần dùng cùng mốc nguyên cho cả hai bước chọn khung và chọn đoạn đổi giờ; chỉ đổi một bước không đủ. Với tốc độ xen kẽ 1×/1,5×/2×/0,5×, bản thu gọn sửa 11 khung sai (2 khung đỏ lẫn từ phần cắt) xuống 0/600. Ở tốc độ 1×, bản thu gọn sửa 29 khung sai (6 khung đỏ) xuống 0/1.152 ở 60 fps. Kiểm tra 24 fps và ca 2× ở cả ba tốc độ khung cho video giải mã trùng bản cũ. Ca 30/60 fps có webcam, mic và tiếng hệ thống (cả khi luồng bắt đầu muộn) giữ nguyên mốc thử; tiếng sớm tối đa 30 ms, như bản trước. Ca cắt lệch 57 ms khỏi mốc chẵn, chạy tốc độ xen kẽ, giảm số khung sai từ 7 xuống 0/600 ở 30 fps và từ 12 xuống 0/1.200 ở 60 fps. Bản thu gọn chưa phát hành; còn bài cắt sát nhau và kiểm tra chi phí xử lý.

**07:02, 14/12 — kiểm tra sát mép cắt cho 0.5.10:** Bài thử mới đánh số khung từ nguồn chuyển động và dùng 96 đoạn, gồm các đoạn liền nhau, đoạn hở và đoạn chỉ dài đúng một khung đầu ra. Bản 0.5.9 nhầm 2/192 khung ở 30 fps và 4/384 ở 60 fps; bản sửa cho đúng cả 576 khung, đúng mốc và không lẫn mẫu từ đoạn bỏ. Bài xem trước thật qua bridge và đoạn lệch 57 ms ở 60 fps chạy lại đều đạt. Đồ thị dựng giữ nguyên với Solid, Blur, Highlight, dự án chỉ có một đoạn, hoặc mốc không biểu diễn được ở độ phân giải microgiây. Trên video thử 96 đoạn ở 480×270/30, năm lượt xen kẽ mỗi bản có trung vị thời gian khoảng **3,76 → 3,12 giây**, CPU **3,87 → 3,23 giây CPU** và đỉnh RAM từng tiến trình như nhau (khoảng 76 MiB). Máy đang chạy thêm kiểm thử; dùng phép đo để kiểm tra không thấy dấu hiệu chậm đi, không coi đây là cam kết tăng tốc. Chưa đo độ mượt hay build trên Mac.

**0.5.10 preview:** Đóng gói bản mã nguồn sau khi bộ kiểm thử Linux đạt, gồm NSH 24/24, đường dựng thực tế qua bridge, thử xem trước/xuất MP4, 120/120 khung chuyển động 60 fps đúng mốc và bài hồi quy mask sẵn có. Thay đổi phát hành: tra timeline dài nhanh hơn và sửa mép cắt cho dự án đủ điều kiện không có mask. Không phải bộ cài Mac.

**07:32, 14/12 — thử giảm phép tính khi kéo playhead:** Thử tra xem playhead có nằm hẳn trong một đoạn để bật nút **Split**, giữ đúng hành vi ở đầu/cuối đoạn, hai đoạn liền nhau và khoảng trống. Bản thử tra 250.000 vị trí trên timeline 512 đoạn trong **139,62 → 32,50 ms** so với quét danh sách; ở 16 đoạn không có lợi. Trong NSH headless trên Linux, năm lượt mỗi cách cho cùng trạng thái nút và timecode. Với timeline 512 đoạn, cả ba cách vẫn ghi **2.898 thao tác giao diện** trong bài tua theo mốc và **799 thao tác** trong bài kéo. Bài kéo giảm trung vị một lần cập nhật từ **282 xuống 192 µs**, nhưng p95 từ **816 lên 905 µs**; bài tua theo mốc có tổng thời gian cập nhật gần như không đổi (**30,33 → 30,04 ms**). Chưa chứng minh kéo mượt hơn; giữ thử nghiệm riêng, không đổi ZIP 0.5.10 hoặc mask. Tiếp theo: đếm lệnh tua thực sự gửi cho trình phát khi kéo/thả, xem có lệnh trùng có thể bỏ mà vẫn tới đúng khung, đặc biệt khi đổi giữa nguồn và bản xem trước. Chưa thử trên Mac.

**Đo ban đầu lượt kéo/thả:** Trên giao diện giả lập, 16 cử chỉ kéo nhanh gửi 16 lệnh lúc kéo và 16 lệnh chốt khi thả; không lệnh chốt nào trùng chính xác mốc lệnh ngay trước đó. Chưa có lý do bỏ lệnh chốt, vì nó đưa video tới vị trí cuối. Cần thử các cử chỉ chậm, đứng ở biên hoặc đổi chế độ giữa lượt kéo; bài này chỉ đếm yêu cầu, không đo tốc độ giải mã.

**08:02, 14/12 — thử tăng tốc bản xem trước nhiều đoạn ở cuối video:** Kéo nhanh, giữ ở mép rồi thả, và chuyển lại sang nguồn đều không lặp chính xác lệnh chốt trước đó; giữ nguyên thao tác kéo. Bản thử riêng mở rộng cách đọc từ điểm giải mã đã xác minh cho bản xem trước đủ điều kiện có 2–8 đoạn, bắt đầu muộn. Chỉ tua luồng màn hình; webcam, mic và tiếng hệ thống vẫn đọc tuần tự. Trên video thử 1080p/60 dài 60 giây, ba đoạn gần cuối dựng ra 191 khung: ba lượt xen kẽ cho trung vị **2,64 → 1,62 giây** và CPU **10,17 → 4,55 giây CPU**, đỉnh RAM một tiến trình khoảng **177 → 180 MiB**. Hình giải mã trùng. Ca khác có video không đều khung, đoạn liền nhau, webcam và tiếng bắt đầu muộn: trùng cả 238 khung, mẫu âm thanh và mốc phát. Tắt tăng tốc, thêm mask hoặc giữ đoạn đầu sớm đều quay về đọc tuần tự. Ca qua bridge một lần ép lỗi mã hóa và lần ép thiếu tiếng đều phục hồi; giữ nguyên kiểm tra bản nháp cũ sau khi đổi mask và xuất tay. Chưa phát hành, chưa thử trên Mac; số đo là thời gian tạo nháp, không phải độ mượt của trình phát.

**Thử dự án 10 phút có webcam, mic và tiếng hệ thống:** Dựng cùng ba đoạn cuối ở 640×360/30. Ba lượt xen kẽ trên Linux cho trung vị **30,57 → 6,36 giây**, CPU **107,80 → 15,58 giây CPU**, đỉnh RAM từng tiến trình khoảng **210 → 217 MiB**. Cả **191 khung hình**, mẫu âm thanh và mốc phát giải mã trùng. Đã gửi clip mẫu có chú thích tiếng Việt để xem trên điện thoại. Bài thử 8 đoạn bật đúng đường đọc nhanh và 9 đoạn vẫn đọc tuần tự. Bản 0.5.10 giữ nguyên; lượt tiếp theo đo ở nguồn 360p quanh ngưỡng để không làm chậm bản nháp nhẹ.

**Video nhẹ không nên bật theo cùng ngưỡng:** Nguồn 360p/30 có webcam và tiếng, ba đoạn, năm lượt xen kẽ. Thời gian trung vị đọc tuần tự → tua nhanh ở các mốc 20,2 / 26,2 / 34,2 / 42,2 giây lần lượt **0,89 → 1,05**, **1,13 → 1,24**, **1,08 → 1,19**, **1,10 → 1,24 giây**. Tất cả bản xuất giải mã trùng, nhưng chi phí kiểm tra điểm tua lấn lợi ích với nguồn nhẹ. Hướng tiếp theo: chỉ bật cho bản xem trước nhiều đoạn của nguồn nặng và bắt đầu đủ muộn; kiểm tra trên và dưới ngưỡng trước khi phát hành. Giữ nguyên đường nhanh hiện có cho dự án một đoạn.

**08:32, 14/12 — kiểm tra nguồn nhẹ ở độ phân giải cao:** Video 1080p/30 gần như tĩnh, nhóm khung đóng dài 14 giây, có webcam, mic và tiếng hệ thống. Điểm yêu cầu tua là giây 36 nhưng điểm giải mã xác minh được là giây 28. Với ba đoạn bắt đầu ở 40,2 giây và ba lượt xen kẽ, thời gian từ gọi bộ dựng đến bản nháp đã kiểm tra giảm **5,09 → 3,83 giây**, CPU **14,06 → 7,47 giây CPU**, RAM đỉnh khoảng **205 → 206 MiB** mỗi tiến trình. Cả 60 khung, mẫu âm thanh và mốc phát trùng. Mốc 40,8 giây cho kết quả **5,26 → 3,96 giây** cùng đầu ra. Bản thử 0.5.11 chỉ thử đọc nhanh ở bản nháp **2–8 đoạn**, bắt đầu từ **40 giây**, diện tích nguồn ít nhất **1.920 × 1.080 pixel**, nhịp trung bình từ **29,97 fps**. Nguồn nhẹ và trường hợp không xác minh được điểm giải mã quay về đọc tuần tự. Đường một đoạn, mask và xuất tay giữ nguyên. Đây là kết quả bộ dựng Linux, không phải độ mượt khi tua trên Mac.

**Chạy lại trên bản có ngưỡng 0.5.11:** Ở mốc 40,2 giây, trung vị **4,95 → 3,80 giây** (CPU **14,23 → 7,18 giây CPU**, RAM đỉnh từng tiến trình **200 → 209 MiB**), vẫn trùng đủ 60 khung, mẫu tiếng và mốc phát. Ở mốc 45,2 giây, điểm yêu cầu giây 41 cách khóa giải mã giây 28 quá xa nên giữ đường tuần tự; đã kiểm tra đầu ra trùng 39 khung và mẫu tiếng. Trung vị gồm bước thử điểm tua **5,12 → 5,36 giây** trong ca bị từ chối; còn chi phí nhỏ khi phải kiểm tra rồi mới quay về đường cũ.

**Chốt mã nguồn 0.5.11 preview:** Qua 24/24 bài giao diện NSH trên Linux, đường editor → Swift → MP4 mẫu 2,500 giây, bản nháp và MP4 qua timeline 96 đoạn, và đủ 120/120 khung chuyển động ở 60 fps với sai số mốc 0 ms. Bài video nhịp khung thay đổi và nguồn âm thanh/webcam bắt đầu muộn giữ nguyên khung và âm thanh; thử lỗi mã hóa, thiếu âm và bản nháp cũ có mask đều đạt các kiểm tra phục hồi. Giữ các kiểm tra mask cũ, không chỉnh thuật toán che. ZIP là mã nguồn; chưa có bộ cài, chưa chạy thử quy trình native trên macOS.

**09:02, 14/12 — để editor nhận bản nháp ngay khi sẵn sàng (0.5.12 preview):** Tách mốc nhấn nút, ghi dự án, gọi bộ dựng, công bố video và hiện trạng thái. Trong 9 lượt dựng thật qua NSH headless và FFmpeg trên Linux, trung vị riêng từ lúc công bố đến lúc editor báo sẵn sàng giảm từ **219 xuống 4 ms**; số lần hỏi trạng thái **39 → 38**. Thời gian dựng thật dao động giữa hai nhóm, nên không kết luận thời gian dựng nhanh hơn. Với cùng 18 độ trễ mô phỏng ở mỗi bản, đảo thứ tự đo A/B rồi B/A, trung vị **nhấn nút → báo sẵn sàng 1,186 → 0,719 giây**; riêng **công bố → báo sẵn sàng 440 → 6 ms**; số lần hỏi trạng thái **33 → 28**. Không phải mọi lượt đều ngay lập tức: lượt mô phỏng lâu nhất sau công bố còn **477 ms**. Bộ dựng, xuất thủ công và phần che không đổi.

**Chốt mã nguồn 0.5.12 preview:** Đạt 26/26 bài giao diện Linux, gồm giữ nguyên khi không hỗ trợ chờ, không hỏi thêm khi editor đang nghỉ hoặc khi xuất thủ công. Bridge kiểm tra quyền trước khi chờ và giữ nhịp trả trạng thái khi video chưa xong; các ca lỗi mã hóa, thiếu âm và bản nháp cũ sau sửa mask vẫn đạt. Luồng editor → Swift → MP4 2,500 giây, timeline 96 đoạn và 120/120 khung chuyển động 60 fps với sai số mốc 0 ms đều đạt. Chưa kiểm chứng trên macOS; không đổi bộ dựng hay thuật toán che.

**09:32, 14/12 — đo bước đọc thông tin webcam và mic; giữ nguyên 0.5.12.** Trên video tổng hợp 640×360/30 có webcam, mic và tiếng hệ thống, thử đọc thông tin webcam và mic song song sau khi đã kiểm tra nguồn màn hình. Tám cặp xen kẽ cho mỗi độ dài, mọi khung đã giải mã, mốc video và mẫu tiếng trùng. Nháp 0,75 giây: bước đọc ba đầu vào **768 → 669 ms**, nhưng thời gian ra nháp **2,145 → 2,147 giây**, CPU tăng khoảng **12%**. Nháp 3,4 giây: ra nháp **2,767 → 2,684 giây** (khoảng 3%), CPU tăng khoảng **7%**. Không đưa bản thử vào sản phẩm: lợi ích nhỏ hoặc không có, lại cần chạy thêm một tiến trình kiểm tra cùng lúc. Các bài editor → MP4, 96 đoạn, 120/120 khung 60 fps và phục hồi lỗi bridge đều đạt trên 0.5.12.

**Kiểm tra đường mở cửa sổ Linux:** NSH có hỗ trợ [gắn trình kiểm thử vào GTK](https://github.com/longbridge/nsh/pull/3870), nhưng máy cloud hiện thiếu thư viện để khởi động trình GTK và không có màn hình/hiển thị ảo sẵn. Chưa đo được lúc khung đúng thật sự xuất hiện. Kết quả báo sẵn sàng trong editor không thay cho phép đo này, cũng không phải kiểm chứng macOS.

**10:02, 14/12 — giảm RAM khi dựng bản nháp nguồn độ phân giải cao (0.5.13 preview):** Chỉ giới hạn luồng **giải mã nguồn màn hình** ở bốn cho bản nháp H.264 MP4/MOV không mask, ảnh gốc thẳng, diện tích ít nhất 3.840 × 2.160 pixel và nhịp nguồn trung bình từ 50 fps. Không đổi bộ mã hóa, tiếng/webcam, kiểm tra điểm tua và đầu ra, hay xuất thủ công. Nếu thử tua thất bại, lượt dựng lại dùng cấu hình giải mã cũ. Với bốn vòng so sánh xen kẽ trên Linux, ba đoạn cuối của nguồn thử 1080p/60 với webcam và tiếng giảm trung vị từ **11,26 → 10,33 giây**, CPU **17,85 → 15,16 giây CPU**, RAM đỉnh của một tiến trình **215 → 175 MiB**. Nháp hai đoạn đầu của nguồn thử 4K/60, có webcam và tiếng: **9,39 → 8,08 giây**, CPU **32,33 → 19,74 giây CPU**, RAM đỉnh **475 → 310 MiB**. **191/87 khung**, mốc video/âm thanh giải mã và mẫu tiếng tương ứng đều trùng với tự chọn số luồng. Hai luồng dùng ít RAM hơn nhưng chậm hơn bốn ở trung vị cả hai ca; chọn bốn để cân bằng. Chỉ bật cho nguồn 4K trở lên trong bản này: thử lại một cặp 1080p giảm RAM nhưng chờ lâu hơn, nên giữ nguyên đường 1080p. Đây là số đo của bộ dựng trên Linux, không phải RAM toàn ứng dụng hay kết quả phát/quay trên Mac.

**Chạy lại trên bản chỉ bật cho nguồn 4K trở lên:** Hai cặp xen kẽ cho cùng video tổng hợp 4K/60 và đầu ra 640×360/30: thời gian **9,82 → 8,49 giây**, CPU **34,44 → 19,90 giây CPU**, RAM đỉnh của một tiến trình **463 → 311 MiB**. Giữ đủ **87 khung**; ảnh, mốc phát và mẫu tiếng giải mã trùng. Không áp mức RAM hoặc tốc độ này cho mọi video hay cho macOS.

**Chốt mã nguồn 0.5.13 preview:** Qua 26/26 bài giao diện Linux, editor → Swift → MP4 mẫu 2,500 giây, timeline 96 đoạn, 120/120 khung 60 fps với sai số mốc 0 ms. Kiểm tra qua bridge xác nhận giới hạn chỉ ở đầu vào màn hình và không dùng khi phục hồi lỗi, có mask hoặc xuất thủ công. Giữ nguyên các kiểm tra mask cũ. Đây là mã nguồn, chưa phải bộ cài Mac và chưa được chạy thử trên macOS.

**10:25, 14/12 — đổi tên không hủy bản xem trước (0.5.14 preview):** Trên 0.5.13, chỉ đổi tên cũng làm bản nháp đã dựng không còn dùng được. Nếu đổi tên lúc đang dựng thì bản nháp đúng bị bỏ khi hoàn tất. Tách mốc lưu toàn bộ dự án khỏi mốc kiểm tra nội dung bản nháp. Chỉ trường tên được giữ nguyên bản nháp; các trường khác tiếp tục làm bản nháp cũ mất hiệu lực. Editor lưu riêng tên lên nội dung hiện tại và cho phép nhập tên trong lúc tạo nháp. Thử giữ bộ dựng tại một mốc, đổi tên rồi thả cho dựng tiếp: giữ đúng khung và tiếng đã giải mã, không gọi bộ dựng lần nữa, tên vẫn còn sau khi mở lại. Đổi tên kèm thêm vùng che đặc trong bài thử ngược lại phải bỏ bản nháp cũ và chỉ hiện bản mới đã che. Giao diện headless giữ cùng bản nháp, vị trí tạm dừng và trạng thái phát qua lần đổi tên sau khi dựng. Đây là kiểm chứng trạng thái của editor và đầu ra trên Linux, không phải phép đo khung hình trên màn hình Mac.

**Chốt mã nguồn 0.5.14 preview:** Đạt 26/26 bài giao diện Linux, luồng editor → Swift → MP4 2,500 giây, timeline 96 đoạn, 120/120 khung chuyển động 60 fps sai số 0 ms. Qua bài đổi tên lúc nháp đang dựng và khi đang xem, đổi tên kèm mask, thử chặn nội dung không hợp lệ gửi nhầm đường đổi tên, các bài nháp 4K, phục hồi lỗi mã hóa/thiếu âm, quyền truy cập, và kiểm tra an toàn mask đã có. Bộ dựng, xuất thủ công và phần che giữ nguyên. Chưa chạy thử trên macOS; ZIP không phải bộ cài.

**11:02, 14/12 — kiểm tra lại kéo timeline, giữ 0.5.14.** Bản đo riêng đưa sáu lượt kéo đổi hướng vào editor NSH headless với dự án mẫu 96 đoạn. Kéo khi đang phát chuyển về tạm dừng; khi kéo tới phần đã cắt, xem nguồn như thiết kế. Quay về bản nháp vẫn nhảy đúng đến 19,19/19,20 giây, rồi chỉnh tốc độ, hoàn tác và xuất. Ghi được 17 lệnh tua trong cả kịch bản, không có hai lệnh liền nhau trùng hoàn toàn. Đối chiếu bản nháp 576 khung và MP4 288 khung: đúng màu, đúng mốc phát, không lọt khung đã cắt. Đây là lệnh gửi tới trình phát và kết quả giải mã trên Linux, chưa đo khung thực sự hiện trên màn hình hay độ mượt macOS. Không đổi cách kéo, không đóng gói bản mới.

**11:26, 14/12 — kiểm tra thoát ứng dụng khi đang dựng.** Mô phỏng hai trường hợp riêng trên Linux: ngắt một kết nối hỏi trạng thái vẫn cho bản nháp hoàn tất; tắt bridge thật khi FFmpeg đang ghi file tạm thì cả Python và FFmpeg dừng trong **5,35 giây** ở ca giữ tiến trình có chủ đích. Không có lượt dựng dự phòng, file nháp dang dở hay thay thế bản đã lưu. Sau khi mở lại, bản xem trước mới trùng bản trước đó. Đây là phép thử vòng đời tiến trình trên clip tổng hợp, không phải đo thời gian thoát thông thường hay kiểm chứng macOS. Không đổi mã chạy và không thêm nút hủy.

**11:38, 14/12 — tiếp tục ngay sau kiểm thử chuyển chế độ (0.5.15 preview).** Qua năm lượt phát rồi chuyển giữa nguồn và nháp headless: mỗi lần chuyển đều tạm dừng, thời gian vẫn khớp nếu điểm đang giữ còn trong video. Headless không phát sự kiện media để đo khung thật hiện lên. Ngay sau đó tái hiện lỗi khác: ở giây 20,25 của nguồn 96 đoạn, điểm này nằm trong đoạn đã cắt; khi mở nháp, 0.5.14 nhảy về đầu. Bản sửa đặt vị trí vào cảnh còn lại kế tiếp, ở giây 10,20 của bản nháp trong bài thử; nếu đứng ở phần cuối đã cắt thì chuyển đến cuối bản nháp. Không đổi bộ dựng, hiệu ứng, mask hay luật lưu. Kịch bản vẫn kiểm tra đổi tốc độ, hoàn tác và toàn bộ khung đã giải mã.

**11:41, 14/12 — nối ngay vòng làm mới bản nháp:** ở bản đang thử, bấm làm mới khi đang xem tại 0,60 giây vẫn nhảy về 0,00. Sửa để giữ vị trí nếu người dùng đã ở bản nháp lúc bấm và vẫn ở đó khi dựng xong; lần dựng đầu giữ cách cũ. Kiểm tra trên cùng giao diện headless dự án 96 đoạn, sau khi làm mới vẫn ở 0,60; tiếp tục kiểm tra đoạn bị cắt và các file đã giải mã. Không đo được khung đang hiện trên macOS.

**Chốt mã nguồn 0.5.15 preview:** Đạt 26/26 bài giao diện Linux, editor → Swift → MP4 mẫu 2,500 giây, dự án 96 đoạn với kiểm tra vị trí sau đoạn cắt và phần đuôi đã cắt và giữ vị trí sau khi làm mới, 120/120 khung chuyển động ở 60 fps với sai số mốc 0 ms. Kiểm lại đổi tên không làm mất nháp, mask và phục hồi khi dựng lỗi. Đây là mã nguồn, chưa thử trên macOS.

**12:02, 14/12 — giữ chế độ xem khi bản nháp dựng xong (0.5.16 preview):** Tái hiện bằng giao diện NSH và FFmpeg thật với bộ dựng được giữ tại một điểm chờ: bấm làm mới nháp, chuyển sang **Source**, tua tới 1,20 giây rồi phát. Bản 0.5.15 tự bật lại nháp, dừng phát và nhảy về 0 khi nháp mới tới. Bản sửa để video nguồn tiếp tục, giữ mốc 1,20 giây của bài thử và vẫn có thể mở nháp mới bằng nút **Draft**. Lần dựng đầu không đổi nếu người dùng không chọn lại chế độ. Áp dụng chỉ ở giao diện, không đụng bộ dựng, tiếng hoặc mask.

**Kiểm tra thêm timeline trộn tốc độ:** Trên mốc 0.5.15, trộn 1×, 1,5×, 2× và 0,5× trên 96 đoạn. Tua sát và đúng mép 10,00 giây của nháp, chuyển qua nguồn rồi làm mới nháp đều giữ đúng mốc. Bản nháp và file xuất đều đủ 600 khung đúng mốc, không lẫn màu đánh dấu phần đã cắt. Đây là video tổng hợp và giao diện headless; chưa kiểm chứng luồng phát hoặc ghi trực tiếp trên macOS.

**Chốt mã nguồn 0.5.16 preview:** 26/26 bài giao diện Linux đạt; giữ nguyên kết quả luồng editor → Swift → MP4 mẫu 2,500 giây, timeline 96 đoạn và 120/120 khung ở 60 fps. Ca riêng chọn Source trong lần dựng đầu cũng giữ nguyên chế độ và mốc sau khi nháp xong. Phục hồi lỗi dựng và các bài an toàn mask vẫn đạt. Chưa thay đổi bộ dựng hay bộ bám, chưa chạy ứng dụng trên macOS.

**12:07, 14/12 — dọn nháp lỗi trong 0.5.17:** Hai lần làm mới thất bại rồi dựng lại để lại hai nháp tạm trên bản hiện tại. Bản thử chỉ dọn đúng file nháp do tác vụ trước tạo, không quét thư mục dự án. Bài Linux có webcam/mic, nhiều đoạn 1080p/60 và chờ trạng thái đều đạt; so sánh toàn bộ khung/âm thanh, giữ nguyên file nguồn, dự án và bản xuất mẫu. Chưa thay quyền đọc, bộ dựng hay mask. Dừng ứng dụng giữa lượt dựng vẫn giữ nháp hoàn thành trước đó. Ở 2×, lỗi dựng trả từ 0,60 giây trên nháp về đúng 1,20 giây ở nguồn. Bài thử giao diện cũng tái hiện nút **Draft** còn bật dù bản nháp đã lỗi; bản sửa bỏ nháp hết hiệu lực và hiện lại nguồn ở cùng mốc (1,20 giây trong bài thử), cho phép dựng lại. Đã qua kiểm thử tích hợp trước khi đóng gói.

**Chốt mã nguồn 0.5.17 preview:** Linux đạt 26/26 bài giao diện, luồng editor → video mẫu 2,500 giây, 96 đoạn và 120/120 khung 60 fps. Bài FFmpeg lỗi thật xác nhận trở về video nguồn tại đúng vị trí, nút Draft chỉ bật lại sau lần dựng thành công. Đường có webcam/mic, nháp cũ với mask và giữ nguyên file xuất cũ đều đạt. Chưa chạy ứng dụng trên macOS.

**12:27, 14/12 — thử thoát trong lúc trình phát chưa đọc hết nháp (0.5.18 preview):** Với video tổng hợp trên Linux, giữ một lượt đọc theo khoảng đang mở. Bản thử trước phải chờ giới hạn 10 giây khi thoát. Bản sửa đóng lượt đọc đó khi thoát. Hai cặp đo trên cùng video cho **10,06 → 0,032 giây** và **10,05 → 0,032 giây**; mở lại vẫn dựng nháp được. Khi ứng dụng còn mở, ca làm mới lỗi vẫn cho lượt đọc đã mở nhận đủ byte, sau đó có thể dựng lại như trước. Thoát bình thường dọn đúng nháp đang giữ; thoát giữa lượt dựng vẫn giữ nháp đã hoàn thành. Không quét thư mục, không đổi thuật toán dựng, đồng bộ, quyền truy cập hay mask. Các số này không phải thời gian thoát trên macOS.

**Chốt mã nguồn 0.5.18 preview:** Đạt 26/26 bài giao diện trên Linux, dựng mẫu 2,500 giây, timeline 96 đoạn, 120/120 khung 60 fps đúng mốc và các bài giữ mask, phục hồi lỗi và đọc nháp. Chỉ ứng dụng dừng tải khi thoát; dữ liệu nguồn và bản xuất giữ nguyên trong bài thử. Chưa chạy trên macOS.

**12:33, 14/12 — kiểm tra lỗi ghi trên dữ liệu tổng hợp, giữ nguyên 0.5.18:** Trên Linux, khi thư mục dự án không cho ghi, bốn thao tác lưu nội dung, đổi tên, dựng nháp và xuất đều báo lỗi; tệp dự án, video nguồn và nháp đang đọc không đổi. Khi thư mục ghi lại được, lưu và xuất thành công. Giới hạn cục bộ FFmpeg ở 4 KiB tái hiện lỗi trong lúc ghi nháp và bản xuất mà không làm đầy đĩa thật: không công bố file lỗi, không sót file dở và dựng lại được; bản xuất cũ nguyên vẹn. Trên mẫu riêng 24 fps, 96 đoạn trộn tốc độ với mép cắt lẻ cho đủ 600 khung đúng mốc và không lẫn khung bị cắt. Chưa xác minh macOS; không đổi mã chạy hay phần che.

**12:36, 14/12 — đo dấu hình và tiếng qua 96 đoạn trộn tốc độ, giữ nguyên 0.5.18:** Với cùng video tổng hợp và webcam/mic bắt đầu trễ, file 45 giây đủ 2.700 khung ở 60 fps và 1.350 khung ở 30 fps, đúng từng mốc khung. Dấu hình màn hình và webcam khớp đồng hồ nguồn đã giải mã trong ±8,34 ms ở 60 fps, ±16,67 ms ở 30 fps. Đo ngưỡng tiếng cho thấy ở 0,5×, tiếng hệ thống bắt đầu sớm 35–40 ms và mic 30–55 ms so với mốc dự kiến; ca tổng hợp xấu nhất mic tới trước hình webcam khoảng 97 ms. Sai số lặp lại theo tốc độ, không thấy tăng dần về cuối timeline. Ca này chưa đại diện người nói, bản ghi thật hay macOS. Thử chia bộ đổi tốc độ thành hai lớp cho tiếng bắt đầu sớm hơn; thử Rubber Band làm xuất hiện nhiều lần vượt ngưỡng trong một xung; đệm đầu không cải thiện nhất quán, và cộng mù 20 ms khiến xung sát mép cắt đi trễ. Chưa thay đổi bộ dựng. Nếu tiếp tục, đo bằng dạng sóng chứa xung đầu/cuối và tiếng gần giọng nói, đồng thời giữ nguyên cao độ và mốc cắt; không bù toàn bộ audio bằng một độ trễ cố định.

**13:04, 14/12 — bỏ qua nhật ký con trỏ khi không dùng (0.5.19 preview):** Nếu tắt cả con trỏ lẫn vòng nhấn, bộ dựng chỉ đọc nhật ký khi webcam đang hiển thị và bật né chỗ nhấn. Zoom đã lưu trong dự án vẫn hoạt động. Với nhật ký tổng hợp 72.002 bản ghi, năm cặp lượt dựng nháp ngắn trên Linux có trung vị **1,042 → 0,823 giây**. Với nguồn tổng hợp đủ 20 phút và cùng đoạn nháp, năm cặp khác có trung vị **1,889 → 1,066 giây**. Mức giảm chỉ áp dụng ca tắt hiệu ứng, không đại diện mọi dự án. So sánh các cấu hình con trỏ, vòng nhấn, webcam cố định, webcam ẩn và webcam né chỗ nhấn: khung đã giải mã, mốc và mẫu âm thanh đều trùng khi so cùng cấu hình, ở cả nháp và bản xuất. Chưa kiểm chứng hành vi trên macOS; không thay đổi mask.

**Chốt mã nguồn 0.5.19 preview:** Linux đạt 26/26 bài giao diện, chỉnh sửa và xuất MP4 mẫu 2,500 giây, timeline 96 đoạn, 120/120 khung ở 60 fps; các bài kiểm tra mask và phục hồi vẫn đạt. So sánh trên dữ liệu tổng hợp, chưa chạy ứng dụng trên macOS.

**13:30, 14/12 — kiểm tra chuyển dự án sau khi dựng nháp:** Hai dự án tổng hợp trùng tên vẫn giữ dữ liệu riêng. Editor headless khóa nút Projects trong lúc dựng; khi dựng xong, mở dự án B hiển thị đúng nguồn, không giữ nháp của A và xuất đúng dấu hình của B. Hai bộ file gốc giữ nguyên. Không thêm hủy tác vụ khi đổi dự án.

**13:33, 14/12 — tạo nền nhanh hơn (0.5.20 preview):** Giảm phép tính cho nền một màu và bóng tĩnh nhưng giữ nguyên từng byte trên 50 kiểu kích thước, góc và màu. Riêng khâu tạo nền mẫu 1080p trên Linux, trung vị bảy lượt: màu phẳng **101,88 → 0,16 ms**, bóng **146,33 → 62,26 ms**, hai màu không bóng **156,08 → 96,48 ms**. Đo cả bản nháp ngắn, năm cặp cho trung vị **1,073 → 0,968 giây** với nền phẳng và **1,268 → 1,128 giây** với bóng; màu, khung giải mã, mốc phát và mẫu tiếng giữ nguyên. Không thay đổi cách làm mask; chưa thử native trên macOS.

**Chốt mã nguồn 0.5.20 preview:** Linux đạt 26/26 bài giao diện, chỉnh sửa và xuất MP4 mẫu 2,500 giây, timeline 96 đoạn, giữ đúng 120/120 khung ở 60 fps và các kiểm tra mask/phục hồi. Đầu ra bản nháp và bản xuất có nền phẳng, nền có bóng, nền hai màu dọc và vuông đều khớp tham chiếu. Chưa xác minh macOS.

**13:34, 14/12 — tìm đoạn cắt chứa phụ đề nhanh hơn (0.5.21 preview):** Thay vì quét mọi đoạn cho mỗi câu, chỉ tìm những đoạn thực sự giao với câu đó. Không đổi nội dung đã thoát ký tự, thứ tự câu, làm tròn mốc hay kiểu chữ. Với 512 đoạn và 3.000 câu mẫu, trung vị bảy lượt tạo tệp phụ đề trên Linux giảm **351 → 51 ms**, các byte đầu ra trùng. Ca xuất thật 96 đoạn và 480 câu tiếng Việt cũng cho đúng 600 khung, mốc hình và mẫu tiếng ở cả nháp lẫn MP4. Đây là thời gian của khâu tạo dữ liệu phụ đề, không phải tốc độ xuất cả video và chưa kiểm chứng trên Mac.

**Chốt mã nguồn 0.5.21 preview:** Đạt 26/26 bài giao diện trên Linux; xuất mẫu 2,500 giây, timeline 96 đoạn, 120/120 khung ở 60 fps, các ca phục hồi lỗi và kiểm tra mask giữ nguyên. Bước tạo nền nhanh hơn từ 0.5.20 được giữ lại. Chưa thử bộ cài hay quy trình native trên macOS.

**14:03, 14/12 — giữ tiếng liền khi chỉ chia đoạn (0.5.22 preview):** Trên dự án tổng hợp, chia một đoạn thành nhiều đoạn liền nhau và giữ nguyên tốc độ từng đoạn vẫn làm bộ đổi tốc độ khởi động lại, đổi dạng sóng ở mép. Bản thử xử lý tiếng liên tục qua các mốc chia không đổi, giữ nguyên mốc mẫu của toàn đoạn. Không gộp qua chỗ bỏ đi dù rất ngắn, hoặc qua điểm đổi tốc độ. Khung hình, mốc video, phụ đề và mask không thay đổi. Bài đối chiếu gồm tiếng hệ thống và mic bắt đầu trễ, tốc độ 0,5×, 1×, 1,5×, 2×; không phải sửa mọi sai lệch 0,5× từng đo ở đoạn cắt thật. Năm cặp dựng nháp Linux trên mẫu 96 đoạn liền ở 0,5×: **3,44 → 2,11 giây** trung vị; khung giải mã và mốc phát trùng. Không dùng số này để suy ra tốc độ các dự án có đoạn bị bỏ hoặc có nhiều mức tốc độ. Chưa thử macOS.

**Chốt mã nguồn 0.5.22 preview:** Ở bài nháp và xuất Linux, đoạn chỉ chia mốc với cùng tốc độ cho mẫu tiếng giống hệt đoạn chưa chia; chỗ bỏ thật hoặc đổi tốc độ vẫn giữ hành vi cũ. Đạt 26/26 bài giao diện, xuất mẫu 2,500 giây, timeline 96 đoạn, 120/120 khung 60 fps và các bài phục hồi, an toàn mask. Chưa chạy trên macOS.

**14:06, 14/12 — giữ đúng khung hình qua mốc chia không đổi (0.5.23 preview):** Khi không có mask, nếu hai đoạn chạm nhau đúng điểm nguồn và cùng tốc độ, bộ dựng đọc hình liên tục qua mốc chia. Timeline, vị trí phát, phụ đề và đường con trỏ không bị gộp. Với nguồn tổng hợp 59,94 fps và mép chia lẻ, 9 ca (xuất 24/30/60 fps ở 0,5×/1×/1,5×) đều có cùng khung giải mã và đúng mốc với đoạn chưa chia. Chỗ bỏ, điểm đổi tốc độ và dự án có mask vẫn theo đường cũ; so nháp/xuất có webcam trễ đều cho đầu ra giống trước ở các ca này. Trong bài thử 96 mốc chia liền ở 0,5×, cả khung và mẫu tiếng của bản nháp giống đoạn chưa chia; thời gian trung vị năm cặp trên Linux giảm **3,77 → 2,35 giây** so với 0.5.21. Kết quả này chỉ áp dụng mẫu có nhiều mốc chia mà không bỏ đoạn. Không khẳng định đã thử trên macOS.

**Chốt mã nguồn 0.5.23 preview:** Linux đạt 26/26 bài giao diện, MP4 mẫu 2,500 giây, timeline hỗn hợp 96 đoạn, 120/120 khung ở 60 fps và các bài hồi quy phục hồi, che an toàn. Âm thanh ở mốc chia giữ nguyên cải tiến 0.5.22. Chưa thử bộ cài hay quay/phát trên macOS.

**14:35, 14/12 · Phase 4, 0.5.24 preview:** Vùng quay tổng hợp 2.048 × 64 làm bản nháp, MP4 và GIF bản 0.5.23 báo một cạnh nhỏ hơn giới hạn. Bản sửa chỉ thêm viền nền khi cạnh canvas tự chọn dưới 64 px, không kéo dãn hình; bản nháp dạng nguồn rất mỏng giới hạn cạnh dài 960 px. Giao diện Linux đã dựng đủ 30 khung nháp, 30 khung MP4 và 15 khung GIF trong ca một giây. Ca dọc 64 × 2.048 có che đặc cũng đã xuất MP4/GIF và kiểm lại các khung. Không thay đổi vị trí mask hay bộ bám. Chưa thử quay vùng mỏng thật hay phát native trên macOS.

**Kiểm tra xuất riêng trước khi sửa:** Từ cùng một clip thử 2 giây, giao diện Linux xuất MP4 HEVC/60 đủ 120 khung và có tiếng, sau đó xuất GIF đủ 30 khung riêng biệt không tiếng dù cài đặt MP4 vẫn là HEVC/60. Mốc GIF lệch tối đa 3,34 ms do độ phân giải 10 ms của định dạng. Không cần thay đổi lựa chọn định dạng hay nhịp khung.

**Chốt mã nguồn 0.5.24 preview:** Linux đạt 26/26 bài giao diện, luồng editor → MP4 mẫu 2,500 giây, dự án 96 đoạn, 120/120 khung chuyển động đúng nhịp 60 fps và các ca che/phục hồi. So với 0.5.23, ca tỷ lệ nguồn thường có webcam, phụ đề, cắt và mask giữ đúng khung đã giải mã, tiếng (nếu có) và mốc phát ở nháp/MP4/GIF. Không có đo kiểm macOS hay tuyên bố tốc độ mới cho dự án thông thường.

**15:02, 14/12 · Phase 4, 0.5.25 preview:** Xem trực tiếp video nguồn chỉ tra những phụ đề có thể chứa mốc tua. Với danh sách có nhiều câu chồng nhau và đã sắp theo mốc đầu, bộ tra vẫn ưu tiên câu xuất hiện trước trong danh sách, không đổi điều kiện bắt đầu/kết thúc. Danh sách không theo thứ tự và danh sách chồng nhau ngắn dùng cách cũ. Bài giao diện headless kiểm tra tua tới/lùi, đúng ranh giới kết thúc và chuyển qua lại khi bản nháp đã có phụ đề riêng. Không đổi phụ đề trong MP4/GIF hay phần che.

**15:03, 14/12 · Tệp SRT độc lập:** Khi dự án có nhiều đoạn cắt và nhiều câu, bước tạo SRT chỉ xét những đoạn cắt giao với mỗi câu. Giữ nguyên thứ tự, Unicode và cách làm tròn mốc. Bài từ giao diện Linux với 512 đoạn ở nhiều tốc độ và 3.000 câu xuất **506.877 byte** trùng từng byte với 0.5.24; file dự án không đổi. Đây là tệp phụ đề, không phải thời gian xuất video hoặc độ mượt trên macOS.

**Chốt mã nguồn 0.5.25 preview:** Linux đạt 27/27 bài giao diện, gồm kiểm tra phụ đề chồng khi tua và chuyển bản nháp; editor → MP4 mẫu 2,500 giây, bài 96 đoạn, 120/120 khung đúng nhịp 60 fps, vùng mỏng và phục hồi/an toàn mask đều đạt. Ở phép đo riêng 125.000 lượt tra trên danh sách 3.000 câu chồng nhau, tổng thời gian trung vị giảm **294 → 16 ms**. Khâu tạo nội dung SRT cho 512 đoạn và 3.000 câu giảm **18,25 → 8,74 ms** (trung vị 11 cặp); không tính ghi đĩa hay thao tác giao diện. Không dùng các số này để suy ra tốc độ phát thật; chưa xác minh macOS.

**15:10, 14/12 · Phase 4, 0.5.26 preview:** Khi timeline dài và có hàng nghìn ô phụ đề rất hẹp chạm hoặc chồng nhau, dải phụ đề vẽ chúng thành các dải liền thay vì dựng từng ô cùng lúc. Không lấp khoảng trống, không gộp dữ liệu gốc; ô đủ rộng vẫn giữ nhãn. Chọn và sửa vẫn tác động đúng từng câu; câu được chọn có viền riêng. Bài đối chiếu biên và kiểm tra giao diện đi qua chỗ chồng nhau, chọn từng câu và xóa đúng câu. Trên dự án tổng hợp 3.000 câu, bản ghi headless Linux cho thấy số nút giao diện ở lần dựng đầu **3.274 → 275**, trung vị năm lượt xen kẽ của khâu dựng giao diện **67,57 → 9,47 ms**. Đây không phải thời gian mở cả dự án hay số khung phát thật.

**Chốt mã nguồn 0.5.26 preview:** Lặp lại phép đo cho cùng 3.274 → 275 nút khi dựng timeline phụ đề dày; thời gian thay đổi giữa các lượt chạy. Linux đạt 28/28 bài giao diện, luồng editor → MP4 mẫu 2,500 giây, 96 đoạn cắt, 120/120 khung đúng nhịp 60 fps, hồi quy mask, vùng mỏng và SRT trùng từng byte. Không thay đổi bộ dựng hoặc phần che; chưa kiểm chứng màn hình phát native hay quay trên macOS.

**16:06, 14/12 · Phase 4, 0.5.27 preview:** Timeline dùng một phép tính vùng chọn chung cho nút tốc độ, Trim/Cut và vị trí đoạn đã chọn, thay vì mỗi nút lặp lại việc quét. Với nhiều đoạn đã sắp thứ tự, tìm đoạn đầu/cuối bằng tìm kiếm nhị phân; xác định cùng tốc độ bằng các nhóm đoạn liên tiếp. Không thay đổi mốc cắt, khoảng trống, speed, phần che hay nội dung xuất. Giao diện công bố trạng thái nút tốc độ đã chọn cho trình đọc màn hình. Bài thử NSH Linux đi qua vùng trống, đoạn cùng/trộn tốc độ, kéo mép vùng chọn và undo; kéo không ghi một chỉnh sửa vào dự án. Đo đối chiếu năm cặp cùng bài kéo trên dự án tổng hợp 96 đoạn, tổng thời gian các lượt cập nhật giao diện headless (không tính dựng cửa sổ đầu) giảm trung vị khoảng **235 → 77 ms**; không phải độ trễ một thao tác hay phép đo phát video native.

**Chốt mã nguồn 0.5.27 preview:** Linux đạt 30/30 bài giao diện, editor → MP4 mẫu 2,500 giây, dự án 96 đoạn, 120/120 khung 60 fps đúng nhịp, kiểm tra vùng mỏng, che và hồi quy phụ đề. Đối chiếu vùng chọn với cách cũ trên timeline đến 2.048 đoạn, gồm vùng trống, hai mép đoạn, vùng bằng không và các tốc độ trộn. Chưa kiểm chứng kéo, phát hay quay trên macOS thật.

**16:33, 14/12 · Phase 4, 0.5.28 preview:** Khi tua, nút Split tìm đoạn liên quan thay vì quét qua các đoạn đã cắt. Nút Cut kiểm tra có phần giữ lại qua hai mép ngoài cùng. Cả hai vẫn dùng đúng luật cũ: sát mép hoặc trong khoảng đã bỏ thì không Split; chọn cả phần còn lại thì không Cut. Ca Linux 96 đoạn tua tiến/lùi qua nhiều mép, Split rồi Hoàn tác giữ đúng trạng thái. Phép đo riêng 125.000 cặp kiểm tra trên 512 đoạn giảm khoảng 242 → 24 ms; đây là tổng thời gian kiểm tra nút, không phải thời gian tua, xuất hay chạy native. Không đổi ảnh/âm thanh, mask hoặc logic lưu.

**Chốt mã nguồn 0.5.28 preview:** Linux đạt 31/31 bài giao diện, MP4 thật từ editor 2,500 giây, dự án 96 đoạn (576 khung nháp, 288 khung xuất, không lọt hình đã cắt), 120/120 khung chuyển động gốc đúng nhịp 60 fps và các kiểm tra an toàn mask. Giữ nguyên phiên bản mask; chưa thử quay, phát hay bộ cài trên macOS.

**17:22, 14/12 · Phase 4, 0.5.29 preview:** Khi bấm vào dải Clip hoặc Phụ đề có nhiều mục, Stillframe tra vị trí bằng chỉ mục thay vì quét từ đầu. Giữ nguyên câu được ưu tiên ở vùng chồng nhau; đúng mép kết thúc thì không chọn câu vừa hết. Nút chọn một câu trong cụm vẫn thuộc về chính câu đó, không gộp dữ liệu. Không thay đổi vùng Zoom/Mask, hành vi phát, luồng dựng, âm thanh hay ghi hình. Thử các đoạn trống, câu chồng, clip đầu/cuối, xóa/cắt và hoàn tác trong NSH headless. Mẫu 3.000 mục, 125.000 lượt chỉ tra vị trí trên Linux, giảm khoảng 844 → 22 ms trong lượt đo đầu; không phải độ trễ một lần bấm hay thời gian hiện khung trên Mac.

**Chốt mã nguồn 0.5.29 preview:** Linux đạt 33/33 bài giao diện, editor → MP4 mẫu 2,500 giây, dự án 96 đoạn giữ đủ 576 khung nháp và 288 khung xuất đúng mốc, cùng 120/120 khung chuyển động ở 60 fps và sai số PTS bằng 0. Hồi quy phần che vẫn đạt, không đổi mã che. Chưa xác minh quay, phát, tua hoặc bộ cài trên macOS.

**14/12 · Phase 4, 0.5.30 preview:** Nếu đóng đúng khi ứng dụng đang ghi bản sao tạm để chuẩn bị dựng, bản cũ vẫn có thể mở tiến trình dựng sau khi đã xử lý tín hiệu thoát. Nay ứng dụng kiểm tra lại trước khi mở bộ dựng, hủy yêu cầu và dọn riêng bản sao tạm. Hai bài thử Linux mô phỏng đúng thứ tự này cho nháp và xuất, giữ nguyên từng byte nội dung dự án, nguồn và bản xuất trước đó. Không đổi cách dựng, mốc hình, phần che hay quy trình quay. Chưa thử khi đóng ứng dụng native trên Mac.

**14/12 · Phase 4, 0.5.31 preview:** Khi không còn chỗ ghi dữ liệu trong lúc lưu dự án hoặc chuẩn bị dựng, app báo giải phóng dung lượng rồi thử lại thay vì trả lỗi kỹ thuật kèm đường dẫn tệp tạm. Bài Linux mô phỏng ghi dở do đầy ổ hoặc hết hạn mức, kiểm tệp tạm được dọn, nguồn/dự án/bản xuất cũ và URL bản nháp đang dùng còn nguyên, rồi lưu và xuất thật sau khi bỏ lỗi. Không dự đoán dung lượng cần cho video, không can thiệp khi encoder đã chạy, không đổi phần che. Chưa thử macOS.

**14/12 · Phase 4, 0.5.32 preview:** Nếu bộ mã hóa báo lỗi ghi đã xác định là đầy ổ hoặc hết hạn mức, Stillframe dừng dựng nháp ngay thay vì tự dựng lại từ đầu. Nhật ký lỗi giữ phần cuối có giới hạn trong bộ nhớ để vẫn báo được lỗi khi ổ không ghi thêm. Lỗi tua/giải mã khác vẫn thử đường dựng tuần tự như trước. Linux với FFmpeg thật ghi dở vào vùng tạm: một lượt nháp lỗi thay vì hai, không có tệp hỏng xuất hiện, không đổi bản xuất cũ hay nguồn. Khi hết lỗi mô phỏng, nháp, MP4 và GIF giống từng byte bản đối chiếu. Chưa thử macOS; không đổi xử lý phần che.

**14/12 · Phase 4, 0.5.33 preview:** Khi lưu thao tác để hoàn tác, dùng lại bản phụ đề đã đóng băng nếu nội dung JSON giống bước liền trước. Không dùng lại mảng còn có thể sửa của người gọi. Sáu cặp thử trên NSH headless Linux, 512 đoạn/3.000 câu: trung vị của từng bước lưu lịch sử giảm 74,88 → 39,23 ms; tổng 20 thao tác đổi màu nền trong phép thử giảm 2,30 → 1,50 giây. 306 trạng thái JSON và khả năng Undo/Redo giống nhau, kể cả sắp lại câu hoặc có mask thay đổi. Không đổi khung/âm thanh khi dựng, chưa đo độ mượt macOS.

**14/12 · Phase 4, 0.5.34 preview:** Chỉ tạo chuỗi mô tả lỗi khi kiểm phụ đề phát hiện lỗi, không bỏ qua kiểm tra hay dùng cache. 772 trường hợp đối chiếu giữ nguyên giá trị hoặc loại/thông báo lỗi, kể cả thứ tự lỗi đầu tiên và dữ liệu có thể thay đổi. Trên fixture NSH headless Linux 512 đoạn/3.000 câu (120 cặp trong cùng phiên, đổi thứ tự), trung vị kiểm tra giảm 12,43 → 8,29 ms. Độ trễ bấm tổng thể nhiễu và phép thử dự án nhỏ không cải thiện rõ, không suy ra hiệu năng phát hoặc macOS. Không đổi mask, dựng hay ghi hình.

**14/12 · Phase 4, 0.5.35 preview:** Khi kéo đầu phát qua đoạn đã cắt ở chế độ Draft, vẫn giữ bản nháp và mốc phát hợp lệ cuối cùng. Nhả ở đoạn giữ lại thì tua đúng mốc trên bản nháp; nhả trong khoảng đã cắt vẫn chuyển sang Source để xem nguồn. Không đổi cách dựng, dữ liệu dự án, âm thanh hay phần che. Kiểm NSH trên Linux ở hai chiều, kéo nhanh/chậm, khe rất nhỏ và cuối timeline; kiểm thêm qua bridge và FFmpeg thật với 96 đoạn và bản nháp 24 giây. Chưa thử phát hoặc kéo trên macOS.

**14/12 · Phase 4, 0.5.36 preview:** Khi mở thư viện, Stillframe đọc tối đa hai tệp dự án cùng lúc trên mỗi lượt lấy danh sách. Vẫn kiểm từng tệp, bỏ qua tệp hỏng, giữ thứ tự khi ngày sửa trùng và đọc lại thay đổi ở lượt sau. Hai lượt đo đối chiếu trên Linux với thư viện tổng hợp 25 và 200 dự án đã kiểm dữ liệu trả về; thư viện chỉ có một dự án không chạy song song. Đây là tốc độ lấy danh sách, không phải mở video hay tốc độ phát trên Mac. Không đổi dữ liệu dự án, phần dựng hay phần che.

**14/12 · Phase 4, 0.5.37 preview:** Thư viện tìm theo tên hoặc mã ngắn đang hiển thị, không phân biệt hoa/thường và nhận tiếng Việt không dấu. Ban đầu hiện tối đa 24 dòng, bấm Show more để xem tiếp. Làm mới vẫn giữ từ khóa và đúng thứ tự; không gọi dịch vụ theo từng phím. Với 200 dự án tổng hợp trong khung NSH 1000 × 660 trên Linux, lượt dựng danh sách giảm từ 1.424 xuống 199 nút giao diện. Khi chỉ có một dự án, ô tìm thêm 5 nút. Đã kiểm tìm và mở một dự án cũ qua bridge thật; không suy ra độ trễ trên macOS. Không đổi phần dựng hay phần che.

**14/12 · Phase 4, 0.5.38 preview:** Hai nút Prev cut và Next cut nhảy tới đầu đoạn được giữ liền trước hoặc sau. Khi xem Draft, dùng mốc thời gian đã đổi tốc độ và vẫn ở Draft. Không đổi vùng Range hoặc ghi dự án; không nhảy vào đoạn bị bỏ. Bài Linux qua NSH thật và bridge/FFmpeg với 96 đoạn ở nhiều tốc độ xác nhận 380 lệnh tua đúng mốc; tệp nháp 648 khung không có dấu thử từ phần đã cắt. Không đổi phần dựng, phần che, hay khẳng định độ trễ hiển thị native.

| Thứ tự | Việc cần làm | Điều kiện để chốt |
| --- | --- | --- |
| 1 | Khi có máy phát native, đo riêng lúc tua tới khi khung đúng xuất hiện. Trên cloud, giữ bài hồi quy mép cắt và vùng mỏng. | Kiểm cả kéo tới/lùi và nhả ở ranh giới cắt. Không dùng phản hồi headless hay thời gian dựng thay cho độ trễ hiển thị. |
| 2 | Giữ các bài hồi quy đầy ổ khi lưu/dựng và khi đóng; chỉ đo thêm nếu có dấu hiệu bất thường. | Tách nháp tạm khỏi dữ liệu gốc; chỉ dùng video tổng hợp và kiểm tra nguyên vẹn bản xuất cũ. Không quét hay xóa dự án của người dùng. |
| 3 | Giữ các bài hồi quy mask đã có; để lại tối ưu bám mask và xác minh native cho Mac. | Không đổi luật che trong các lần tối ưu ngoài mask. Không gọi ZIP mã nguồn là bộ cài. |

### Phase 5 · Xác minh và đóng gói macOS — chưa kiểm chứng
- Khi có môi trường macOS phù hợp, build với Apple SDK; thử mở từ Finder, cấp/từ chối quyền, quay cửa sổ và xuất cùng mic, webcam, tiếng hệ thống. Kiểm tra cả quay ngắn và dài; ghi rõ phiên bản macOS và phần cứng đã thử.
- Chỉ gọi là bộ cài phát hành sau khi ký, notarize và thử trên máy sạch. Không coi bản ZIP mã nguồn, thử nghiệm Linux hay Apple Vision chưa chạy là bằng chứng đã hoàn thành.
- Phase này không chặn việc tiếp tục đo và cải tiến Phase 4. Xem [checklist macOS](QA.md).

## Quy tắc bàn giao giữa các lượt

- Trước khi làm, đọc mục **Việc cần làm tiếp** và lấy bản đã xác minh gần nhất làm mốc. Giữ nguyên ZIP của mốc trước.
- Sau mỗi thay đổi đáng kể, cập nhật ngay tài liệu này: **ngày/giờ, phase, phiên bản, đã thay đổi gì, đã chạy bài thử nào, còn vướng gì và việc cụ thể kế tiếp**. Với bài thử thất bại, ghi cách tái hiện và lý do không phát hành.
- Nếu chỉ chạy lại và kết quả không đổi, ghi thời điểm ở Activity, không tạo bản mới. Quy trình và lệnh kiểm thử nằm trong [MAINTENANCE.md](MAINTENANCE.md).

**14/12 · Phase 4, 0.5.39 preview:** Sửa lỗi **New recording** dùng lại màn hình từ phiên trước. Danh sách thiết bị được xóa trước khi mở recorder mới; **Load sources** chọn từ danh sách vừa tải, còn **Refresh** trong một phiên giữ đúng lựa chọn và khóa Start nếu nguồn đã biến mất. Mic, camera và âm hệ thống mặc định tắt. Đã tái hiện lỗi khi nguồn cũ biến mất và khi danh sách đổi thứ tự; bản sửa qua cả hai ca trên NSH Web/Linux với nguồn mô phỏng. Không quay thật, không thay đổi bộ dựng hay mask.

**Tiếp theo:** Kiểm chứng quyền và danh tính thiết bị khi ngắt/cắm lại trên macOS. Trên Linux, tiếp tục ưu tiên các vấn đề làm chậm thao tác hoặc làm sai bản dựng có thể tái hiện.

**14/12 · Phase 4, 0.5.40 preview:** Công tắc System audio nay dịch núm và đổi màu cùng trạng thái; vẫn mặc định tắt và hỗ trợ bàn phím. Khi dựng lại bản nháp, tạm chặn mở Draft từ URL cũ mà không rời Source hoặc tháo trình phát đã mở. Dựng xong mới mở bản nháp mới. Từ chối trước khi dựng vẫn cho mở bản nháp cũ đã xác nhận hợp lệ; khi không xác nhận được trạng thái, không mở URL cũ.

**Đã kiểm:** NSH Web/Linux, thiết bị mô phỏng: hai lần bấm đổi chiều dịch núm 15 px và trở về đúng vị trí ban đầu, không tự gửi lệnh ghi. Với 96 đoạn, số yêu cầu bản nháp đã thu hồi giảm từ 2 xuống 0; giữ đúng 576 khung xuất và không đổi tệp dự án. Chưa kiểm trên Mac.

**Tiếp theo:** Kiểm tiếp thao tác bàn phím với các công tắc tùy biến và tính ổn định khi tua, phát trên Mac. Không đổi phần che hoặc engine ở bản này.

**14/12 · Phase 4, 0.5.41 preview:** Khi dùng bàn phím để Split, Cut, Undo hoặc Redo và nút đó vừa tự khóa, chuyển focus về vùng phát để có thể tiếp tục hoàn tác/làm lại mà không cần bấm chuột. Chỉ bắt phím Undo/Redo trong vùng phát khi lệnh tương ứng thực sự dùng được; các ô nhập giữ phím sửa văn bản riêng.

**Đã kiểm:** NSH Web/Linux với 96 đoạn: Split thành 97, Undo về 96 đúng các mốc, mỗi thao tác lưu đúng một lần. Kiểm thêm mười thao tác liên tiếp, chuột, focus trong ô timecode, phím Ctrl/Meta và trường hợp hết lịch sử. Không đổi JSON format, bộ dựng, quay hoặc mask. Chưa kiểm phím trên Mac thật.

**Tiếp theo:** Kiểm hành vi phím kiểu Mac qua AppKit và đo độ trễ khi chỉnh timeline dài trên thiết bị thật.

**14/12 · Phase 4, 0.5.42 preview:** Giảm phần âm thanh đọc thừa trước từng đoạn trong nháp dài đủ điều kiện. Chỉ dùng cho nháp không mask, có cả tiếng hệ thống và mic AAC 44,1/48 kHz, không bật khử nhiễu hoặc chuẩn hóa; mốc nguồn phải khớp mẫu 48 kHz và mốc dựng khớp bước 5 ms. Chỉ bật khi còn ít nhất 96 nhóm sau khi gom và tổng thời gian đọc trước đủ lớn. Nháp không đủ điều kiện và xuất tay giữ đường cũ. Có thể tắt bằng STILLFRAME_DRAFT_AUDIO_GROUPS=0.

**Đã kiểm:** Ba cặp Linux nháp 320 × 180/30, 96 đoạn từ nguồn 480 giây: trung vị 42,54 → 18,33 giây, CPU 47,97 → 21,22 giây, RAM đỉnh tiến trình 126,12 → 125,69 MiB. MP4, 648 khung và 1.037.312 mẫu AAC giải mã mỗi kênh trùng. Đối chứng 48 giây, VFR đủ điều kiện, webcam và API giữ đầu ra; trường hợp chỉ có mic/cắt nửa mẫu đi đường cũ. Đã kiểm dựng lại một lần khi lỗi bộ lọc; không thử lại khi hủy hoặc hết dung lượng. Không phải số đo chung cho mọi nháp hoặc trên Mac.

**Còn lại:** Đo trên Mac và các kiểu project khác trước khi nới điều kiện. Ở ca VFR mép cắt lẻ, bản cũ có thể lệch PTS AAC khoảng 5 ms so với đếm mẫu; bản này không chỉnh đồng hồ.

**14/12 · Phase 4, 0.5.43 preview:** Giữ bản nháp, mốc phát và Range nếu thao tác không đổi nội dung: chọn lại tốc độ đang dùng trong vùng, Trim khi vùng đã chứa hết phần giữ, hoặc phím S ngay tại mép không cắt được. Đổi tốc độ thật, cắt hoặc Trim có thay đổi vẫn lưu như trước.

**Đã kiểm:** 96 và 200 đoạn trên NSH/Linux với kéo hai đầu Range đảo chiều, thả và hủy; sáu ca hồi quy. Trong luồng Web với bridge và MP4 tổng hợp thật, ba lệnh không đổi giảm từ 3 xuống 0 yêu cầu lưu và giữ Draft ở 2,00 giây. Đổi 2×, Undo và Trim thật mỗi thao tác đúng một lần lưu, không đổi tệp nguồn. Chưa kiểm trên macOS.

**Tiếp theo:** Kiểm tính đáp ứng khi sửa liên tục trên thiết bị Mac; phần Core, dựng và mask không đổi.

**14/12 · Phase 4, 0.5.44 preview:** Chuỗi phím mũi tên tính từ mốc phát xuất phát và số bước nguyên, thay vì đổi qua lại đồng hồ Source và Draft ở mỗi lần nhấn. Giữ bước 1/30 giây, Shift 1 giây; ngắt chuỗi khi tua bằng cách khác hoặc khi đồng hồ phát đổi. Không làm tròn các mốc người dùng đặt có chủ ý.

**Đã kiểm:** NSH Web/Linux 1000 × 660, dự án 200 đoạn, nhiều tốc độ. Sau 15 lần nhấn, Draft vẫn 0,50 giây và mép nguồn đúng 2,00 giây. Không tạo đoạn thứ 201 dưới một phần tỷ giây, không lưu thừa. Ca 5 lần, đảo chiều, chạm hai đầu, đổi chế độ và mốc lệch 1 ns có chủ ý dùng kiểm thử hồi quy. Chưa thử trên Mac.

**Tiếp theo:** Kiểm phím tua và vị trí phát native; không đổi FPS xuất, engine, capture hoặc mask.

**14/12 · Phase 4, 0.5.45 preview:** Khi bấm để tua trên chính câu phụ đề đang chọn hoặc giữa hai chỗ trống khi soạn câu mới, giữ chữ chưa lưu (kể cả khi người dùng chủ ý xóa trắng). Bấm chọn câu khác vẫn nạp nội dung câu đó. Chỉ Add/Update mới lưu thay đổi.

**Đã kiểm:** Cùng kịch bản trên NSH Web/Linux 1000 × 660 và bridge thật: .44 làm mất chữ ở hai ca; bản sửa giữ chữ và chỉ tua, không gửi lệnh lưu hoặc thêm bước hoàn tác. Kiểm thêm câu chồng nhau, chế độ Draft, chọn câu khác và lưu chủ động. Chưa thử macOS; không đổi ghi hình, bộ dựng hay phần che.

**Tiếp theo:** Sửa lỗi đã thấy khi rà soát .44: ô đoạn ngắn khó thấy trên timeline dày dù dữ liệu vẫn đủ. Giữ đúng độ rộng theo thời gian và không lấp khoảng trống.

**14/12 · Phase 4, 0.5.46 preview:** Bỏ viền và góc bo của ô Video hẹp dưới 3 điểm bố cục để không che hết màu đoạn. Không nới chiều rộng hoặc đổi vị trí thật, khoảng trống, thao tác bấm hay mốc cắt.

**Đã kiểm:** Trên NSH Web/Linux 1000 × 660, 199 đoạn dài 62,5 ms đều hiện màu (trước đó không thấy ở tâm ô); cả 198 khe giữa các đoạn giữ màu nền. Thử co giãn cửa sổ rồi thu lại; từ 3 điểm trở lên, làn Video trùng từng điểm ảnh với bản trước. Bấm các mốc trong đoạn, trong khe và ở mép không phát sinh lần lưu. Không bảo đảm mọi đoạn dưới một điểm ảnh đều nhìn thấy. Chưa kiểm macOS.

**Tiếp theo:** Kiểm độ tương phản và khả năng nhận ra đoạn ngắn ở các tỉ lệ màn hình Mac khác nhau; tiếp tục đo những thao tác chỉnh timeline nặng trên dự án tổng hợp. Không đổi bộ dựng, ghi hình hay phần che ở bản này.

**15/12 · Phase 4, 0.5.47 preview:** Khi chữ phụ đề còn đang soạn, chân cửa sổ không báo đã lưu hết. Thông báo chỉ rõ cần chọn Add hoặc Update; nếu vùng không có hình thì hướng dẫn chọn vùng trước, nếu xóa trắng câu cũ thì hướng dẫn Delete. Lỗi và tiến trình đang chạy vẫn được ưu tiên. Đường dẫn và nút sao chép của bản xuất trước vẫn dùng được.

**Đã kiểm:** NSH Web/Linux 1000 × 660 và kiểm thử hồi quy: sửa câu, ô New trống hoặc có chữ, xóa trắng, quay về chữ cũ, tua và đổi tab. Thông báo không ghi dự án hay thay đổi Add/Update/Delete và Undo. Chưa kiểm thao tác trên macOS; không đổi bộ dựng, ghi hình hoặc phần che.

**Tiếp theo:** Kiểm tiếp độ rõ khi chỉnh phụ đề bằng bàn phím trên Mac, và thử các thao tác timeline với dự án tổng hợp dài trên cloud.

**15/12 · Phase 4, 0.5.48 preview:** Khi thả thanh tua, chỉ bỏ lệnh trùng nếu lần kéo đó đã gửi đúng mốc cho cùng trình phát đang tạm dừng. Vẫn tua chính xác khi kéo nhanh làm gộp lệnh, khi thả vào khe đã cắt, hoặc khi đổi Source/Draft, video hay mốc.

**Đã kiểm:** Bài đối chiếu 19 ca với dự án 200 đoạn ở nhiều tốc độ giữ nguyên vị trí và chế độ cuối. NSH Web/Linux dùng bridge thật và video mẫu: sáu lượt kéo ngắn giảm từ 12 xuống 6 sự kiện bắt đầu tua, vẫn hoàn tất sáu lần ở đúng mốc. Không ghi dự án và không đổi bộ dựng hay phần che. Đây là số lệnh, không phải số đo độ trễ hay FPS trên Mac.

**Tiếp theo:** Đo độ trễ hiển thị trên macOS khi có máy phù hợp; trên cloud giữ hồi quy thả trong khe, gộp thao tác nhanh và đổi nguồn.

**15/12 · Phase 4, 0.5.49 preview:** Khi rời trình dựng qua Projects (kể cả phím tắt) hoặc New recording, hỏi trước nếu còn chữ phụ đề chưa áp dụng. Stay hoặc đóng hộp thoại giữ nguyên chữ và mốc phát; chỉ Discard and continue mới rời. Kiểm ngay trước khi chuyển để không bỏ chữ vừa gõ trong lúc tải. Không tự áp dụng phụ đề hay thay đổi lệnh lưu hiện có.

**Đã kiểm:** NSH Web/Linux với hai dự án tổng hợp 200 đoạn: chọn Stay, đóng hộp, rồi chủ động bỏ chữ và mở qua dự án khác; các JSON giữ nguyên. Các bài hồi quy kiểm thêm tải hoặc lưu lỗi, bấm lặp, gõ trong lúc tải, và ô không có thay đổi thật. Chưa kiểm hộp thoại native trên macOS.

**Còn lại:** Bản này chưa thay đổi khi đóng ứng dụng hoặc chọn câu phụ đề khác; chưa đổi bộ dựng, ghi hình hay phần che.

**15/12 · Phase 4, 0.5.50 preview:** Khi kéo đầu cuối của Range mà đoạn đang chọn không đổi, không áp lại màu chọn cho từng ô Video. Khi thực sự chọn đoạn khác, màu, mốc và thao tác dựng vẫn như cũ.

**Đã kiểm:** NSH release trên Linux, 12 bước kéo mỗi chiều: mẫu 512 đoạn giảm từ 6.385 xuống 241 thao tác cập nhật, mẫu 96 đoạn từ 1.393 xuống 241. Số lần commit giao diện và số mục gắn UI không đổi; 12 bước Seek vẫn đúng 103 thao tác. Kiểm 2× và Undo với đúng đoạn. Năm cặp ảnh từ NSH Web/Linux ở mẫu 512 đoạn trùng từng điểm ảnh và chỉnh Range không ghi dự án. Đây là số thao tác cập nhật, không phải đo độ trễ hoặc FPS trên macOS.

**Tiếp theo:** Đo khi thao tác trên Mac hoặc khi kéo Range trong dự án lớn khác. Không đổi bộ dựng, ghi hình hoặc phần che.

**15/12 · Phase 4, 0.5.51 preview:** Nút Open trong Projects có nhãn trợ năng gồm tên và mã dự án ngắn đang hiển thị, để phân biệt cả khi hai dự án trùng tên. Tên trống dùng Recording với mã ngắn. Chữ trên nút, tìm kiếm, tải thêm và thao tác mở không đổi.

**Đã kiểm:** Trong NSH Web/Linux, bốn nút có nhãn riêng, tìm không dấu, mở đúng ID, làm mới sau khi đổi tên, và tải thêm hàng. Hai ảnh so với 0.5.50 trước/sau lọc trùng từng byte. Chưa thử VoiceOver trên macOS.

**Tiếp theo:** Kiểm VoiceOver và phím Tab trên macOS khi có môi trường phù hợp. Không đổi bộ dựng hoặc phần che ở bản này.

**15/12 · Phase 4, 0.5.52 preview:** Khi kích hoạt Show more bằng bàn phím, thư viện đưa nút Open của dự án đầu tiên vừa thêm vào tầm nhìn và chuyển tiêu điểm tới đó. Bấm bằng chuột không ép cuộn hay chuyển tiêu điểm. Tìm kiếm, thứ tự và số yêu cầu mạng không đổi.

**Đã kiểm:** NSH Web/Linux 1000 × 660 với 55 dự án, lọc còn 52: Enter đến hàng 25, Tab/Shift+Tab đi đúng hai hàng cạnh nhau, Space tải tới hàng 49 và Enter sau đó mở đúng dự án. Kiểm thêm 24 kết quả, đổi tìm kiếm trong lúc Refresh và giữ nguyên vị trí khi dùng chuột. Chưa kiểm VoiceOver hay AppKit trên macOS.

**Tiếp theo:** Kiểm bàn phím và tiêu điểm trên macOS; không đổi bộ dựng, phần che hay dữ liệu dự án.

**15/12 · Phase 4, 0.5.53 preview:** Chọn lại đúng tỉ lệ khung, nền, góc webcam hoặc giá trị hình ảnh đang dùng không làm ứng dụng dừng phát, rời Draft hay lưu dự án thêm. Giá trị thực sự khác vẫn được áp dụng và hoàn tác như trước.

**Đã kiểm:** NSH/Linux mẫu 96 và 512 đoạn (đang phát hoặc tạm dừng) giữ Draft, mốc phát và Range khi chọn lại. NSH Web/Linux qua bridge thật, ba thao tác chọn lại trong Source giảm từ 3 xuống 0 yêu cầu lưu và giữ nguyên mốc 2,50 giây. Đã kiểm đổi sang 4:5, đổi màu/vị trí webcam và Undo. Chưa kiểm trên macOS; không đổi ghi hình, bộ dựng hoặc mask.

**Tiếp theo:** Tiếp tục kiểm các thao tác lặp trong editor dài và đo độ trễ hiển thị khi có môi trường macOS.

**15/12 · Phase 4, 0.5.54 preview:** Khi dùng bàn phím để dựng hoặc làm mới Draft, tiêu điểm trở về timeline sau khi nút tự khóa. Dùng tiếp phím mũi tên mà không phải Tab thêm. Không kéo tiêu điểm về khi tác vụ hoàn tất nếu người dùng đã chuyển sang chỗ khác; thao tác chuột giữ nguyên.

**Đã kiểm:** NSH Linux đối chứng .53 mất phím tua khi nút tự khóa; ca mới giữ điều hướng trong cả Source và Draft, Enter và Space. Kiểm người dùng chuyển sang ô nhập khi đang chờ, chỉ một yêu cầu cho mỗi lượt, giữ nguyên xử lý phát, lưu, xuất và mask.

**Tiếp theo:** Thử tiêu điểm và phím mũi tên bằng AppKit/VoiceOver khi có macOS thật. Kết quả Web/Linux không thay cho kiểm tra native.

**15/12 · Phase 4, 0.5.55 preview:** Khi kéo nhanh thanh tua lúc video đang dừng, nếu dừng tay mà vẫn giữ chuột, hình theo kịp mốc mới mà không cần nhả. Chỉ bù một lệnh tua nếu lượt di cuối đã bị gộp, sau khoảng 65 ms không di tiếp. Không giữ lệnh chờ nếu đã nhả, đổi trình phát, đổi dự án hoặc bỏ thao tác.

**Đã kiểm:** NSH Web/Linux, sáu cặp với 96 hoặc 512 đoạn, kéo nhanh từ 2,50 tới 3,75 giây và chủ động giữ khoảng 1,13 giây. Bản trước chỉ tua khi nhả; ứng viên phát lệnh trong lúc giữ sau trung vị 66,5 ms, callback báo khung video sau 98,5 ms. Đây là phép đo trình duyệt với video tổng hợp, không phải độ trễ hiển thị macOS. Cả hai bản gửi ba lệnh tua cho mỗi cử chỉ; bản mới không gửi trùng khi nhả. Kéo liên tục 24 hoặc 48 bước vẫn lần lượt 7 hoặc 13 lệnh. Ca đổi cỡ cửa sổ vẫn thả đúng mốc; không ghi dự án.

**Tiếp theo:** Đo độ trễ khung thật trên macOS khi có máy phù hợp. Không đổi cách ghi, bộ dựng, mốc đồng bộ và phần che.

**15/12 · Phase 4, 0.5.56 preview:** Khi chuyển câu phụ đề trong bảng Text, timeline chỉ cập nhật kiểu hiển thị các ô đổi trạng thái chọn. Không đổi chữ, mốc, thao tác chỉnh hoặc cách dựng phụ đề.

**Đã kiểm:** NSH release trên Linux, cùng mốc chọn qua lại: với 48, 500 và 1.000 câu rời, số thao tác UI từ 89, 541 và 1.041 xuống 43. Ca 1.000 câu liền đã gộp vẫn 42. Mở Text và mở lại vẫn 301/333 thao tác. Web/Linux qua bridge thật với 512 đoạn và 1.000 câu tổng hợp: vị trí, màu, ảnh dải, chữ và mốc giữ nguyên qua chín bước, không ghi dự án. Kiểm riêng bỏ chọn và hộp thoại giữ phụ đề chưa áp dụng.

**Tiếp theo:** Đo thao tác và tiêu điểm trên Mac. Số thao tác NSH không phải FPS, mức RAM toàn app hay thời gian phản hồi macOS.

**15/12 · Phase 4, 0.5.57 preview:** Khi Undo hoặc Redo một thay đổi khác, như đổi tỷ lệ khung, giữ chữ phụ đề chưa áp dụng nếu danh sách câu, thời lượng và vùng nguồn còn khớp. Giữ cả khi đang soạn câu mới hoặc đã xóa trắng ô nhập. Không ghi chữ nháp vào dự án. Nếu vùng nguồn nằm trong phần vừa bị cắt, giữ chữ nhưng không cho áp dụng vào vùng không còn hình.

**Đã kiểm:** NSH/Linux với 96 và 512 đoạn, 1.000 câu: Undo và Redo bằng bàn phím, sửa/New/để trống, đổi chế độ và tab, vùng lọt vào khe rồi khôi phục, và hộp thoại ở lại. Mỗi lệnh chỉ ghi bản dự án đã áp dụng; Undo khi chính danh sách câu đổi vẫn khôi phục dữ liệu đã lưu như trước.

**Còn nợ:** Khi lịch sử thực sự đổi danh sách câu hoặc nguồn/thời lượng/vùng không còn hợp lệ, bản này giữ hành vi cũ để không đưa chữ nháp vào nhầm câu. Cần thiết kế cách hỏi giữ/bỏ riêng. Chưa kiểm macOS.

**15/12 · Phase 4, 0.5.58 preview:** Khi đang soạn phụ đề chưa áp dụng và Undo/Redo sắp đổi chính danh sách phụ đề đã lưu, ứng dụng hỏi trước khi bỏ nháp. **Stay** hoặc đóng hộp thoại giữ nguyên chữ, vùng, dự án và lịch sử. Chỉ xác nhận mới chạy đúng một bước Undo hoặc Redo; không lưu chữ nháp. Hoàn tác thay đổi không liên quan vẫn giữ nháp mà không hỏi như 0.5.57.

**Đã kiểm:** NSH/Linux với 2 và 1.000 câu: cả hai chiều lịch sử, giữ/bỏ, phím lặp, và bỏ qua trả lời đã cũ khi nội dung, vùng chọn hoặc dự án đổi. Truy cập đích Undo/Redo để kiểm trước mà không di chuyển lịch sử. Không đổi số thao tác chuyển câu hoặc kéo Range. Không đổi mask, render hoặc dữ liệu xuất.

**Tiếp theo:** Kiểm hộp thoại, tiêu điểm và VoiceOver trên macOS thật khi có thiết bị. Không coi xác nhận Web/Linux là xác nhận native.

**15/12 · Phase 4, 0.5.59 preview:** Phím Escape chỉ được đếm ngược quay phim xử lý khi đếm thực sự đang chạy. Ngoài lúc đó, Escape đóng hộp thoại phụ đề trên NSH Web mà không bỏ chữ nháp, không ghi dự án.

**Đã kiểm:** NSH Web/Linux: Escape đóng hộp thoại trước Undo và Redo, giữ nguồn 2,25–2,75 giây và bản nháp; khi mở bằng Enter, tiêu điểm trở lại nút Undo. Enter mặc định vẫn chọn Stay, xác nhận vẫn chỉ gửi một lệnh đúng hướng. Fixture đếm 3 và 5 giây thử hủy bằng Escape, thử nút hủy và một lần hết giờ giả lập, không quay thật. Phím chỉ đăng ký và gỡ một lần mỗi lượt.

**Tiếp theo:** Kiểm thao tác Escape, VoiceOver và đếm ngược trên AppKit thật khi có macOS. Không đổi mask, trình dựng hoặc dữ liệu xuất.

**15/12 · Phase 4, 0.5.60 preview:** Khi dùng bàn phím bấm Prev cut, Next cut hoặc Go và nút vừa bấm tự khóa, tiêu điểm về timeline để tiếp tục tua bằng mũi tên. Không chuyển tiêu điểm theo cách này khi bấm chuột, nhập mốc trong ô thời gian hoặc nút vẫn còn dùng được.

**Đã kiểm:** NSH Web/Linux 1000 × 660 với 96/512 đoạn trên Source và với Draft giả lập: 16 ca ở hai biên và 8 ca Go hợp lệ bằng Enter/Space. Một lệnh tua cho mỗi lần bấm, Range giữ nguyên, không ghi dự án. Kiểm thêm Tab/Shift+Tab, mốc sai, Enter trong ô nhập và chuyển qua khe. Không đổi bản dựng hoặc xuất.

**Tiếp theo:** Kiểm tiếp tiêu điểm, hành vi phím và VoiceOver trên AppKit thật; mô phỏng fixture Mac không phải chạy trên macOS.

**15/12 · Phase 4, 0.5.61 preview:** Sửa lỗi chặn mở lại dự án đã lưu mask. Editor khởi tạo trạng thái Source/Draft trước khi tính lớp phủ mask; không đổi cách vẽ, bám, dự phòng khi mất dấu hoặc xuất.

**Đã kiểm:** Bản 0.5.60 trên Linux mở được dự án không có mask, nhưng không mở editor nếu dự án có lớp phủ đã lưu. Bản mới kiểm các mẫu rỗng, mask tĩnh solid/blur/highlight, mask đã bám và mất dấu, gồm mẫu chưa từng nhận diện được khung. Kiểm cả mở từ Projects và không chồng thêm lớp phủ lên Draft đã dựng trong fixture. Không sửa project nguồn, tệp media hay bộ dựng.

**Tiếp theo:** Kiểm mở dự án cũ trên macOS thật và giữ các bài hồi quy an toàn hiện có. Sửa lỗi mốc cuối Draft riêng; không tối ưu mask trong lượt này.

**15/12 · Phase 4, 0.5.62 preview:** Bấm lại tab Region đang chọn không đặt lại vùng quay. Vùng tùy chỉnh giữ nguyên; nếu ô kích thước đang trống hoặc vùng vượt biên thì Start vẫn khóa. Chỉ nút Reset hoặc thao tác đổi chế độ/nguồn thực sự mới giữ cách đặt lại như trước.

**Đã kiểm:** NSH Web/Linux ở tỉ lệ 1× và 2× với nguồn giả lập. Vùng [17,42,320,240] điểm giữ nguyên khi bấm lại bằng chuột, Enter hoặc Space, kể cả sau Refresh/thay thứ tự nguồn. Vùng không hợp lệ vẫn không cho bắt đầu. Kiểm nút Reset, chuyển Display → Region và chọn màn hình thực sự khác. Không gửi Start, không quay, không sửa helper ghi hình.

**Tiếp theo:** Kiểm điểm logic và quyền quay ScreenCaptureKit trên macOS thật. Không suy từ thử nghiệm Web sang kết quả quay.

**15/12 · Phase 4, 0.5.63 preview:** Nhập đúng mốc cuối Draft không còn bị báo ngoài phạm vi chỉ vì sai số số thực khi cộng các đoạn. Khi sai khác chỉ ở mức làm tròn biểu diễn, dùng đúng mốc cuối của mô hình; vẫn từ chối thời gian thật sự vượt.

**Đã kiểm:** Dự án ba đoạn có Draft dài 2 giây nhưng tổng số thực là 1,9999999999999996. Bản cũ từ chối mốc 2,00; bản mới chấp nhận nhập số, dạng phút–giây và phím hoặc chuột, một lệnh tua mỗi lần. Vẫn từ chối 2,000000001 giây trong ca này. Kiểm thêm timeline pha tốc độ và Source không đổi. NSH Web/Linux dùng trạng thái Draft thử nghiệm; không đổi tệp, phần che, bộ dựng hay cách xuất.

**Tiếp theo:** Đo trên các bản Draft native với nguồn Mac thật khi có môi trường phù hợp. Không thay đổi quy tắc phần thời gian bị cắt.

**15/12 · Phase 4, 0.5.64 preview:** Nhập mốc giờ không hợp lệ hiện cảnh báo riêng cạnh Go. Khi sửa mốc, cảnh báo này biến mất mà không xóa kết quả xuất, nút Copy path, chi tiết lỗi xem trước, cảnh báo lưu hay mất kết nối.

**Đã kiểm:** NSH Web/Linux 1000 × 660, tám cặp nhập sai → đúng qua ô nhập và nút Go trên Source và Draft giả lập: mốc sai không tua, mốc đúng tua một lần, giữ Range và không ghi dự án. Kiểm thông báo đã xuất, lỗi dựng đến muộn và lỗi mạng với dữ liệu tổng hợp; lỗi lưu dùng fixture riêng. Không đổi bộ dựng, logic mốc thời gian, ghi hình hay mask.

**Tiếp theo:** Thử đọc cảnh báo qua VoiceOver và trình bày trên Mac thật. Không suy trợ năng native từ ARIA của Web.

**15/12 · Phase 4, 0.5.65 preview:** Khi chọn vùng Zoom trên timeline, chỉ đổi kiểu hiển thị các ô thực sự đổi trạng thái chọn. Không đổi vùng, mốc, chuyển động hay cách chọn và xuất.

**Đã kiểm:** NSH/Linux, 96/512 đoạn và 48/500 vùng Zoom rời: khi chuyển giữa hai ô, 97/549 thao tác cập nhật → 51; bỏ chọn 130/582 → 83. Vẫn một lệnh tua mỗi lượt chọn, cùng số mục được dựng, không ghi dự án. Số thao tác mở editor và mở lại bảng Zoom không đổi. NSH Web/Linux với dữ liệu tổng hợp: vị trí, màu và ảnh đối chiếu khớp từng byte.

**Tiếp theo:** Đo phản hồi và bộ nhớ của app trên Mac. Số thao tác NSH không phải FPS; không suy giảm RAM từ ca này. Không đổi phần che, ghi hình, bộ dựng hoặc xuất.

**15/12 · Phase 1, 0.5.66 preview:** Khi lần quay do người dùng bắt đầu báo lỗi nguồn cụ thể (màn hình hoặc cửa sổ biến mất, vùng nằm ngoài màn hình), giữ lỗi gốc và hướng dẫn bấm Refresh sources rồi chọn lại hoặc kiểm tra vùng. Không tự làm mới danh sách, đổi nguồn, khóa nút hay thử quay lại.

**Đã kiểm:** 12 ca NSH headless và 14 ca NSH Web/Linux với nguồn tổng hợp. Kiểm cả nguồn thay đổi khi đang đếm ngược, nút Start sau Refresh và chọn lại, lỗi sai loại nguồn, lỗi quyền/mic, hủy đếm ngược và lỗi nhận được ngoài lượt quay hiện tại. Không đổi payload, kết nối bridge, mask hoặc xuất.

**Tiếp theo:** Kiểm tra ngắt màn hình hoặc đóng cửa sổ trong lúc đếm ngược khi có macOS thật; trên Linux chưa xác minh quyền hay thực tế ghi hình. Quay lại ưu tiên độ nhẹ của timeline/xuất.

**15/12 · Phase 4, 0.5.67 preview:** Ba nút lọc màu trong Frame hiện đúng là đang khóa khi chờ dựng Draft, thay vì trông dùng được nhưng bấm không hiệu lực. Tự mở lại khi dựng xong hoặc lỗi; không đưa lựa chọn vào hàng chờ và không đổi bộ dựng.

**Đã kiểm:** Hai ca mới lỗi ở bản cũ và qua ở bản sửa trong NSH headless. Giao diện NSH Web/Linux 1000 × 660 với dữ liệu tổng hợp: Tab bỏ qua nút đang khóa, sự cố kết nối và kết quả dựng không cướp focus ô thời gian. Kiểm Enter/Space, giữ mute/tạm dừng/Range, đồng hồ ở tốc độ 2×, 0 lần ghi dự án. Không đổi tự lưu hay phần che.

**Tiếp theo:** Đối chiếu bố cục, trạng thái nút và trình tự focus với VoiceOver khi có macOS thật. Chưa xác minh điều khiển native trên Mac.

**15/12 · Phase 4, 0.5.68 preview:** Khi playhead di chuyển, chỉ gửi cập nhật cho Prev cut, Next cut, In, Out và Split nếu trạng thái khóa của chính nút đó thật sự thay đổi. Không đổi mốc tua, đồng hồ, quy tắc cắt hay chọn Range.

**Đã kiểm:** 7 cặp chạy đổi thứ tự, mỗi lượt 26 bước kéo khi tạm dừng. Dự án 1/8/512 đoạn lần lượt giảm 195→125, 251→133, 278→162 lệnh JS→NSH; cùng lượt commit/bố cục, 26 lệnh Seek và 0 ghi dự án. Đối chiếu 50 điểm giao diện 1000 × 660 trên NSH Web/Linux: cờ nút, cue, mốc thời gian, vị trí và Range khớp. Kiểm thêm ticks Source và Draft mô phỏng. Không đổi phần che hay bộ dựng.

**Tiếp theo:** Đo thời gian phản hồi và FPS trên Mac khi có thiết bị. Hai bản Web không đổi số lần DOM cập nhật trong các bước mà cờ giữ nguyên; giảm lệnh NSH không đồng nghĩa giảm lần vẽ khung hình.

**15/12 · Phase 4, 0.5.69 preview:** Hai công tắc **Reduce microphone noise** và **Normalize audio** trong Mix hiện khóa đúng khi editor đang bận và không thể thay đổi thiết lập. Trước khi bắt đầu tự lưu, vẫn nhận thao tác như cũ. Không thay quy tắc lưu, tự thử lại hay bộ xử lý âm thanh.

**Đã kiểm:** 3 ca hồi quy trước/sau và NSH Web/Linux với cầu nối mô phỏng: hai lần nhấn trước khi lưu được nhận; khi đang lưu, nút mờ, bàn phím Tab bỏ qua và nhấn không tạo lệnh hay để lại lời nhắc chờ. Khi lưu lỗi, giữ lựa chọn và báo lỗi; chỉ thử lại khi bấm Save. Khi tác vụ xong, không giành focus của ô nhập hoặc nút khác. Không quay hay xử lý mic thật.

**Tiếp theo:** Xác minh trình tự focus, trợ năng và thiết lập audio native trên Mac. Chưa xác định đây có phải đúng công tắc từng được báo lỗi hay không.

**15/12 · Phase 4, 0.5.70 preview:** Khi track webcam H.264 MOV/MP4 khai báo điểm bắt đầu trễ và các dấu thời gian khớp nhau, không lặp ngược khung webcam đầu tiên về trước lúc nó bắt đầu. Ẩn cả viền trong phần chờ. Với track bắt đầu ở 0 hoặc không xác định được thời điểm một cách nhất quán, giữ đường xử lý cũ. Giữ nguyên các khung đen được mã hóa thật, không đổi thu hình, âm thanh hoặc mask.

**Đã kiểm:** FFmpeg/Linux, webcam mô phỏng vào ở 0,40 giây. Bản cũ hiện hình 12/24 khung quá sớm ở 30/60 fps; bản mới hiện đúng khung 12/24 (tính từ 0), giữ màn hình bên dưới trước đó. Kiểm VFR, đảo thứ tự khung, biên cắt, khoảng trống, cắt trước webcam, 1×/2×/0,5×, viền và đường tạo Draft seek nhanh so với đọc tuần tự; không mở thêm ffprobe hay giải mã lại. Số khung, PTS và tiếng đã giải mã giữ nguyên.

**Tiếp theo:** Kiểm MOV do camera thật trên macOS ghi, chưa suy từ đầu vào tổng hợp. Sai khác thời điểm phát hiện onset âm thanh trong fixture làm chậm 0,5× thuộc phép đo riêng; bản này không đổi âm thanh.

**15/12 · Phase 4, 0.5.71 preview:** Hai thanh âm lượng **System audio** và **Microphone** cùng nút cộng/trừ thể hiện đúng khóa khi editor đang bận. Bỏ mức kéo chưa áp dụng lúc khóa bắt đầu; chỉ thả chuột sau khi mở khóa không tự ghi lại mức cũ. Bàn phím và lần kéo mới vẫn hoạt động khi rảnh.

**Đã kiểm:** NSH headless và NSH Web/Linux với lần xuất GIF, xem trước và lưu mô phỏng, cả thành công lẫn lỗi. Giữ chuột xuyên qua lần lưu rồi thả mà không di chuyển: từ hai lần ghi ở bản trước xuống đúng một lần đã yêu cầu; hủy cử chỉ luôn trở lại mức đang lưu, không ghi thêm. Không đổi tự lưu, xử lý âm thanh, mask hay thời gian phát.

**Giới hạn và bước tiếp:** Trên Web, nếu đã giữ chuột trước khi khóa, SDK có thể còn vẽ núm theo con trỏ cho tới khi thả/hủy; số và trợ năng trở lại mức đã chọn, không có lần lưu cũ. Kiểm biểu hiện tương ứng trên macOS khi có thiết bị.

**15/12 · Phase 4, 0.5.72 preview:** Các công tắc hiện/lật/né điểm bấm của webcam và bóng đổ, nền chuyển màu, con trỏ, hiệu ứng nhấp trong màn dựng báo đúng là tạm khóa khi chưa thể chỉnh. Khi rảnh, vẫn nhận thao tác ngay như cũ. Không đổi quay, bộ dựng, mask, âm thanh hay quy tắc lưu.

**Đã kiểm:** NSH Web/Linux 1000 × 660 với webcam và sự kiện tổng hợp, xem trước/xuất GIF/lưu mô phỏng. Khi bận, Tab bỏ qua công tắc khóa và không phát sinh ghi. Khi rảnh, cả bảy công tắc đổi bằng chuột hoặc bàn phím và ghi đúng lựa chọn. Sau lỗi lưu, chỉ thử lại khi người dùng bấm Save. Không đổi focus của ô thời gian khi tác vụ kết thúc.

**Tiếp theo:** Đối chiếu cách hiển thị và thứ tự Tab với VoiceOver trên Mac. Không suy các kết quả Web là đã xác minh macOS.

**15/12 · Phase 4, 0.5.73 preview:** Các nút ghi ngay trong Frame và Camera (tỉ lệ, vị trí, hình, ô chọn màu) và các thanh chỉnh liên quan khóa khi editor đang bận. Các ô nhập mã màu đang mở vẫn gõ được; Apply hoặc Enter bị chặn không làm mất chữ. Không tự áp dụng khi tác vụ xong.

**Đã kiểm:** NSH Web/Linux 1000 × 660 với lưu/xem trước mô phỏng: thả hoặc hủy kéo Camera size/Padding xuyên qua lần lưu không ghi thêm, giá trị và tiêu điểm đúng sau tác vụ. Sau lỗi chỉ thử lại khi bấm Save. Đổi màu khi rảnh hoặc chủ động nhấn Apply sau khi mở khóa mới ghi đúng lựa chọn, không ghi thêm với cùng giá trị. Không đổi lưu, bộ dựng, mask, âm thanh hay trình phát.

**Giới hạn và bước tiếp:** Chỉ giữ chữ trong ô còn mở, không đổi vòng đời khi chuyển tab. Núm đã giữ trước khóa có thể còn theo con trỏ cho tới khi thả/hủy trên Web, nhưng không ghi lại mức cũ. Kiểm Native macOS và VoiceOver khi có thiết bị.

**15/12 · Phase 4, 0.5.74 preview:** Khi hủy thay phụ đề hoặc nhập SRT lỗi, giữ câu đã chọn và chữ đang soạn. Hộp xác nhận nói rõ khi thay sẽ bỏ bản nháp hiện tại. Nếu dữ liệu thay đổi trong lúc chờ xác nhận, không gửi lệnh cũ. Chỉ sau khi nhập thành công mới đổi lựa chọn; chữ mới gõ trong khi chờ có thể giữ làm câu mới, không gắn nhầm vào câu được nhập.

**Đã kiểm:** Hai dự án tổng hợp, NSH headless và NSH Web/Linux 1000 × 660 với cầu nối thật. Cancel/Escape giữ bản nháp câu 3/5, Range và mốc 2 giây; không ghi dự án. SRT sai nhận lỗi và giữ cả chữ/tệp; Replace hợp lệ mới nhập các câu mới. Kiểm thay nháp trong lúc chờ xác nhận hoặc gửi, không đổi cách cắt, mốc phụ đề, trình phát, xuất hoặc mask.

**Tiếp theo:** Kiểm riêng lượng tử hóa mốc SRT cực ngắn ở tốc độ 4× khi xuất, không thuộc bản sửa nhập này. Cần macOS thật để kiểm focus và trợ năng.

**15/12 · Phase 4, 0.5.75 preview:** Xuất SRT không ghi câu có hai mốc thời gian trùng nhau sau làm tròn. Nếu một phần câu còn lại ở biên cắt rất ngắn, giữ tối thiểu 1 ms chỉ khi không vượt đoạn giữ hoặc làm hai câu vốn rời nhau thành chồng nhau. Nếu không có chỗ hợp lệ, báo mốc cần chỉnh trước khi ghi tệp; không xóa chữ hay ghi đè tệp cũ.

**Đã kiểm:** Ca tổng hợp đoạn 4× làm phần còn lại 0,25 ms xuất thành 0,600–0,601 giây, giữ đủ sáu câu và nhập lại được. Ca bị kẹp giữa hai câu hoặc bị giới hạn bởi biên cắt báo lỗi và không sinh tệp. Kiểm cả đường xuất dự án nhiều đoạn/phụ đề: ca hợp lệ 8.571 câu khớp từng byte với bản cũ, mẫu dày có biên không thể đặt 1 ms được từ chối. Không đổi mốc của câu đã biểu diễn được, nhập SRT hay phụ đề được đưa thẳng vào video.

**Tiếp theo:** Khi gặp cảnh báo, có thể kéo dài câu hoặc giảm tốc đoạn rồi chủ động thử xuất lại. Đây là quy tắc tệp SRT trên Linux; chưa xác minh trong đầu phát/phần mềm bên thứ ba trên Mac.

**15/12 · Phase 4, 0.5.76 preview:** Khi dựng Draft thất bại, báo “Preview failed” thay vì “Export failed”. Nếu xuất MP4/GIF thất bại vẫn báo “Export failed”. Giữ lý do lỗi, thông báo hết dung lượng, mã thoát và thao tác thử lại thủ công. Không đổi cách dựng, đồng hồ dự án, lịch sử hay mask.

**Đã kiểm:** NSH Web/Linux 1000 × 660, dữ liệu tổng hợp, bridge và FFmpeg thật. Sau khi đổi tốc trong vùng 1,60–2,40 giây, dời tệp mic để cả hai thao tác báo đúng nhãn. Source vẫn ở 2,00 giây, vùng chọn không đổi, Draft cũ không mở lại được và Undo/Redo lưu đúng. Khôi phục tệp rồi bấm dựng lại: MP4 xem trước dài 6,00 giây, 180 hình ở 30 fps, cùng mốc kết thúc hình và tiếng. Kiểm cả lỗi FFmpeg, lỗi không có chẩn đoán, hết dung lượng và hủy.

**Tiếp theo:** Giữ kiểm thử Draft và MP4/GIF tách biệt khi thay thông báo; kiểm phát và quyền ghi âm trên macOS thật khi có môi trường. Các ca trên không xác minh AppKit, ScreenCaptureKit hay thiết bị.

**15/12 · Phase 4, 0.5.77 preview:** Khi cầu nối đã nhận lệnh xuất nhưng phản hồi bị ngắt, giao diện kiểm lại đúng lệnh và hiện đúng tiến độ hoặc đường dẫn tệp. Không tự gửi lệnh xuất lần hai. Nếu không xác nhận được, báo kiểm tra thư mục dự án trước khi thử lại. Lượt đã dùng không khởi chạy thêm dù lệnh cũ đến muộn. Không đổi cách dựng, mask hay thiết lập xuất.

**Đã kiểm:** Linux, dữ liệu tổng hợp. NSH Web dùng bridge và FFmpeg thật: ngắt phản hồi nhận lệnh vẫn nhận đúng Copy path; đối chứng chỉ một POST, một MP4 dài 4,80 giây, 144 hình 30 fps và 230.400 mẫu tiếng khai báo, từng byte như 0.5.76. Tệp nguồn, dự án, Draft và vị trí phát giữ nguyên. Kiểm thêm nối lại sau mất trạng thái; nếu lệnh không tới bridge, không nhận nhầm tệp trước và không tự xuất. Kiểm lỗi hết dung lượng trước khi chạy bộ dựng và lệnh đến muộn sau lần bấm lại.

**Tiếp theo:** Giữ bài kiểm mất phản hồi và kiểm nối lại ứng dụng native với cùng vòng đời trên macOS thật khi có môi trường. Chưa xác minh AppKit, ScreenCaptureKit, quyền thiết bị hay kết nối native.

**15/12 · Phase 4, 0.5.78 preview:** Nếu Save hoặc một thao tác như Projects đã bắt đầu lưu bản chỉnh hiện tại, hủy bộ hẹn tự lưu trùng bản chỉnh đó. Nếu lệnh lỗi hoặc chưa nhận được xác nhận, giữ bản chỉnh và không tự gửi lại. Vẫn có thể lưu lại chủ động; một chỉnh sửa mới vẫn được tự lưu sau 1,1 giây.

**Đã kiểm:** NSH Web/Linux và bridge với hai dự án tổng hợp. Lỗi lưu nhanh và chậm đều giữ dự án đang mở và báo lỗi, không tự gửi lại. Kiểm lưu thành công gần hạn hẹn giờ, lưu lại chủ động, chỉnh tiếp rồi tự lưu và mở lại hai dự án; lịch sử Undo không lẫn, khung hình Source và nội dung đã lưu đúng, nguồn không đổi. Không đổi dựng, xuất, phụ đề hay mask.

**Tiếp theo:** Kiểm vòng đời lưu với ứng dụng macOS thật khi có môi trường; chưa xác minh AppKit hay thiết bị.

**15/12 · Phase 4, 0.5.79 preview:** Trên Web, thanh System audio và Microphone không mất tiêu điểm khi tự lưu thay đổi do chính thanh đó nhận từ bàn phím. Chờ lưu xong rồi có thể nhấn mũi tên tiếp. Khi đang lưu, thanh báo trạng thái chờ, không nhận thêm lệnh chỉnh và app không tự giành lại tiêu điểm.

**Đã kiểm:** NSH Web/Linux và bridge thật ở 1000 × 660. Chỉnh nhiều nấc, chọn Frame khi đang lưu, thử bấm xen, kéo qua lần khóa và thử lỗi lưu. Không ghi nhầm kênh, gửi lại lệnh cũ hay đổi tệp nguồn; thao tác mới sau khi mở khóa vẫn dùng được. Các công tắc, khóa khi dựng/xuất, thời gian tự lưu và đường native giữ nguyên.

**Tiếp theo:** Kiểm thứ tự tiêu điểm và lời đọc trạng thái trên macOS/VoiceOver khi có môi trường; chưa xác định đây là điều khiển người dùng từng báo.

**15/12 · Phase 4, 0.5.80 preview:** Thêm Choose SRT trong tab Text trên Web. Chọn một tệp .srt UTF‑8 tối đa 256 KiB để xem và sửa trước. Việc chọn tệp không ghi dự án; vẫn phải bấm Import from text, rồi xác nhận Replace nếu đã có phụ đề. Giữ Paste SRT, không ghi đè chữ đang soạn và bỏ kết quả đến muộn nếu đã đổi tab, dự án hay nội dung.

**Đã kiểm:** NSH 0.9.0 Web/Linux với bridge thật, hai câu có tiếng Việt/emoji và BOM/CRLF. Hủy, đổi dự án, UTF‑8 sai, tệp quá giới hạn và hủy Replace không nhập gì. Chỉ một lần nhập sau Replace, giữ đúng thời gian nguồn 0,20–0,80 và 3,10–4,35 giây, không tự lưu/dựng/xuất và không đổi tệp nguồn.

**Tiếp theo:** Luồng native giữ Paste SRT. Hộp thoại tệp và trợ năng trên macOS chưa xác minh; chưa mở luồng chọn tệp native hoặc âm thanh.

**15/12 · Phase 4, 0.5.81 preview:** Nếu không lưu được video đã dựng vào tên đích, báo kiểm tra thư mục dự án hoặc quyền ghi. Không đưa tên thư mục riêng hay đường dẫn tạm vào thông báo. Giữ riêng lỗi hết dung lượng và phân biệt dựng thử với xuất; không tự dựng lại, không thay dữ liệu đã lưu.

**Đã kiểm:** Gói Linux/NSH Web với bridge và FFmpeg thật. Thư mục chắn đúng tên MP4 mới làm lượt xuất thất bại, không trả đường dẫn thành công. Draft đang mở và MP4 xuất trước đó giữ nguyên, nút mở khóa. Gỡ vật cản và bấm lại đúng một lần: MP4 2,50 giây, 75 hình ở 30 fps, tiếng tới mẫu 120.000, trùng từng byte với bản trước. Dự án và nguồn giữ nguyên, tệp tạm được dọn. Kiểm thêm lỗi hết dung lượng và nhãn Draft/Export.

**Tiếp theo:** Kiểm lỗi ghi trên thư mục dự án macOS khi có môi trường native. Chưa xác minh AppKit, hộp báo lỗi và thiết bị thật.

**15/12 · Phase 4, 0.5.82 preview:** Projects và phím tắt mở danh sách hỏi trước khi bỏ văn bản SRT chưa nhập, dù dán tay hay chọn tệp trên Web. Stay hoặc Escape giữ nguyên nội dung và vị trí chỉnh. Nếu nút Discard đã được xác nhận nhưng văn bản đổi trong lúc hộp thoại mở, yêu cầu cũ không rời dự án. Thông báo cue đang sửa vẫn được ưu tiên; xác nhận rời không tự nhập, lưu phụ đề hay dựng video. Xóa hết văn bản, chỉ nhập khoảng trắng hoặc nhập thành công không còn báo nháp cho nội dung đó.

**Đã kiểm:** NSH Web/Linux đóng gói và bridge thật với hai dự án tổng hợp. Giữ văn bản sau Stay/Escape, chỉ bỏ khi xác nhận, mở lại đúng dự án và nguồn. Nhập thủ công một lần sau Replace, đúng thời điểm nguồn; trả lời chậm không xóa bản mới. Không đổi luồng mask, dựng hoặc xuất.

**Tiếp theo:** Kiểm hành vi hộp thoại và tiêu điểm trên macOS/AppKit khi có môi trường. Ngoài điều hướng Projects, cơ chế thoát không đổi.


**15/12 · Phase 4, 0.5.83 preview:** Nếu bản sao dự án thiếu tệp camera.mov được tham chiếu, tắt Show camera trong Mix rồi chủ động dựng hoặc xuất lại. Khi vẫn bật camera, lỗi thiếu tệp ngăn xuất để không âm thầm bỏ lớp camera. Ngoại lệ chỉ dành cho tệp camera mang đúng tên, thật sự chưa có trong thư mục dự án; không áp dụng cho liên kết, tệp ngoài thư mục hoặc các nguồn khác. Không sửa tham chiếu hay tự thử lại.

**Đã kiểm:** Gói NSH Web/Linux, bridge và FFmpeg thật. Dự án tổng hợp thiếu camera báo lỗi khi bật; khi tắt, cả Draft và MP4 không có lớp webcam. Sau khi khôi phục đúng tệp, chủ động bật lại và dựng cho thấy khung camera đúng góc, lật và viền. So nhịp 30 fps, thời lượng và PCM, giữ tệp nguồn và bản xuất trước. Kiểm thêm đường dẫn không hợp lệ và liên kết trỏ ra ngoài thư mục.

**Tiếp theo:** Kiểm trường hợp bản sao thiếu tệp và luồng phục hồi trên macOS; chưa xác minh AppKit, ScreenCaptureKit hoặc webcam thật.


**15/12 · Phase 4, 0.5.84 preview:** Khi Refresh draft không nhận được phản hồi và không đọc được trạng thái ngay sau đó, Web không tự gửi lại lệnh dựng. Sau khi cùng dự án kết nối lại, chỉ đưa trở lại Draft được bridge xác nhận đã hoàn tất; nếu báo một bản mới, không mở lại đường dẫn cũ. Người dùng tự chọn Draft hoặc dùng Reload video để tải lại hình hiện đang lỗi. Vị trí mới nhất theo mốc nguồn được giữ, không tự phát.

**Đã kiểm:** NSH Web/Linux đóng gói với cầu nối thật và clip 2×/0,5×. Bấm Reload video giữ đúng mốc nguồn mới rồi chọn Draft đúng thời gian đã quy đổi. Trạng thái lạc hậu, dự án khác hoặc video không giải mã được không gây phát lại hay dựng thêm. Không đổi mã dựng, mask, quy tắc lưu, quyền hay luồng native.

**Tiếp theo:** Kiểm hành vi tương ứng trên macOS khi có môi trường; bản sửa chỉ áp dụng Web.


**15/12 · Phase 4, 0.5.85 preview:** Source trên Web chỉnh hướng nền hai màu theo khung đang hiển thị. Hai trục ngang và dọc góp ngang nhau vào độ chuyển màu, như bản đã dựng, cả khi đổi tỷ lệ hoặc kích thước cửa sổ. Đây vẫn là khung hướng dẫn, không áp dụng các lớp chỉ có trong Draft và bản xuất. Không đổi luồng dựng, màu đã lưu, mask hay giao diện native.

**Đã kiểm:** NSH Web/Linux đóng gói với bridge thật. So màu trên khung dọc, ngang, vuông và Original; so cả kích thước cửa sổ sau khi đổi. Đổi màn hình hoặc kích thước không tự ghi hay dựng. Nền một màu, ô mã màu chưa áp dụng và Undo giữ hành vi cũ. Draft và MP4 đối chứng không đổi.

**Tiếp theo:** Kiểm riêng góc chuyển màu của khung hướng dẫn trên macOS/AppKit khi có môi trường; khác biệt giữa khung hướng dẫn và bản dựng vẫn phải được ghi rõ.

**15/12 · Phase 4, 0.5.86 preview:** Nút Review ở chân trình dựng lần lượt chọn từng khoảng mất bám đang được đếm, kể cả khoảng lồng nhau hoặc trùng mốc. Khi tua, phát, đổi chế độ xem hoặc đổi mask/cắt, Review lại chọn theo mốc đang xem. Inspect next gap vẫn chỉ duyệt vùng đang chọn. Review không lưu, dựng hay chạy bám theo.

**Đã kiểm:** NSH Web/Linux đóng gói với bridge thật và dữ liệu tổng hợp. Kiểm bấm chuột, Enter/Space, focus, vòng lại, khoảng trùng giữa và tua chủ động. Các tệp nguồn và dự án không đổi khi duyệt. Vẫn che kín lớp màn hình khi mất bám Sensitive; không đổi mã dựng hay quy tắc che.

**Tiếp theo:** Chưa kiểm chứng phím, nút hay hình xem trước trên macOS native.

**16/12 · Phase 4, 0.5.87 preview: chuyển động trong bản Draft sau khi cắt.** Trước đây, bản xem trước đủ 30 khung/giây nhưng có thể lấy các khung nguồn 0, 2, 5, 6 thay vì 0, 2, 4, 6. Khi cuộn nhanh, cùng một quãng thời gian có lúc nhảy ba bước, có lúc chỉ một. Sau khi chọn phần giữ lại, bộ dựng đưa mốc hình về đúng nhịp 60 trước khi lấy mẫu cho Draft 30. Không thêm lần đọc video, không đổi âm thanh hay bản xuất.

**Phạm vi:** Chỉ khi xem trước H.264 từ một video màn hình H.264 MOV/MP4 thẳng, bắt đầu ở 0, có thể kèm tiếng hệ thống trong cùng tệp. Cần ít nhất hai phần giữ lại rời nhau, tốc độ 1×, các biên trùng nhịp 30 và thỏa điều kiện mốc nguyên microgiây của bộ dựng. Các dự án có webcam, mic riêng, tệp sự kiện con trỏ, mask, zoom, hiệu ứng màu, phụ đề hoặc nhánh tua nhanh vẫn đi đường cũ. Không dùng thông số tốc độ khung trung bình để suy đoán video đều khung.

**Đã kiểm trên Linux:** Nguồn tổng hợp 2560 × 1440, 60 fps, 192 khung có mã nhận diện, cuộn và kéo cửa sổ. Bỏ đoạn [0,9; 1,7) giây: bản cũ lấy lệch một khung ở 25/72 mốc Draft. Bản sửa khớp 72/72 mốc của bản xuất 60 fps; giữ 144 khung xuất đúng thứ tự, chuyển từ 53 sang 102 ở chỗ cắt. Kiểm riêng video 30, 60000/1001 và video nhịp không đều nhưng báo trung bình 60. Đây là kiểm tra nội dung tệp, không phải phép đo tốc độ vẽ giao diện hoặc quay thật.

**Tiếp theo:** Đối chiếu các biên lẻ và dự án có sự kiện con trỏ trước khi cân nhắc mở rộng. Vẫn cần kiểm chứng phát và quay trên macOS.


**16/12 · Phase 4, 0.5.88 preview: xem trước mượt khi dùng bộ lọc màu.** Cùng điều kiện với 0.5.87, Draft 30 fps sau cắt giờ lấy đúng khung khi bật Mono hoặc Warm. Hai bộ lọc chỉ chỉnh màu từng khung sau khi lấy mẫu, không đổi vị trí, nhịp hay công thức màu. Mọi điều kiện khác giữ nguyên: zoom, phụ đề, mask, webcam/mic, dữ liệu con trỏ, tua nhanh và biên cắt ngoài phạm vi vẫn dùng nhánh cũ. Không đổi tệp xuất.

**Đã kiểm trên Linux:** NSH Web đóng gói và bridge thật. Nguồn tổng hợp 1440p60 với cửa sổ di chuyển, nội dung cuộn và mã khung; cắt [0,7; 1,4) giây. Natural → Mono → Warm → Natural: cả bốn bản dựng khớp 75/75 mốc, hai bản Natural giống từng byte. Hợp lệ hóa màu từng khung, mốc video không đều và tệp xuất; không tự dựng lại khi chỉ đổi màu hay chọn lại màu hiện tại. Bản xuất 60 fps giữ đúng 150 khung và âm thanh như 0.5.87. Không phải phép đo tốc độ hiển thị hay kiểm tra quay thật.

**Tiếp theo:** Giữ riêng bài thử biên lệch nhịp, hiệu ứng có chuyển động và nguồn có dữ liệu con trỏ trước khi mở rộng. Chưa kiểm chứng cài/ghi/phát trên macOS.

**16/12 · Phase 4, 0.5.89 preview: giữ chỉnh sửa khi Draft mất kết nối.** Khi mất phản hồi của một lượt dựng, người dùng có thể chỉnh trên Source trước khi bridge kết nối lại. App không dùng kết quả được dựng từ nội dung cũ để mở Draft mới. Chỉnh sửa chưa lưu vẫn hiển thị, không tự gửi lại yêu cầu lưu hoặc dựng. Khi lưu và chọn Render preview, Draft dùng nội dung vừa lưu.

**Kiểm định:** NSH Web/Linux đóng gói với bridge và FFmpeg thật, nguồn tổng hợp 4 giây có tiếng. Giả lập mất hai phản hồi rồi chọn 2×; bản cũ phát quá mốc 2 giây dù đồng hồ báo hết. Bản sửa giữ Source và trạng thái chưa lưu. Lưu rồi dựng lại cho hình và tiếng dài 2 giây, 60 khung. Giữ các luồng nối lại không đổi nội dung và đổi sang dự án khác.

**Tiếp theo:** Kiểm lại khi có ứng dụng native trên macOS. Không sửa thuật toán dựng, mask, ghi hình hay xuất.


**16/12 · Phase 4, 0.5.90 preview: nút màu phản ánh trạng thái khóa chỉnh sửa.** Natural, Mono và Warm khóa cùng các nút chỉnh khung trong lúc lưu, dựng hoặc xuất. Không nhận chuột hay Tab khi khóa; sau khi mở khóa, lựa chọn màu giữ nguyên và chỉ đổi khi có thao tác mới. Nhấn trong lúc bận không để lại lời nhắc đang bận sau khi lưu xong.

**Kiểm định:** NSH Web/Linux đóng gói với cầu nối thật và dữ liệu tổng hợp, giữ phản hồi lưu để kiểm khi bận. So trạng thái trợ năng, Tab, Enter và chuột, lưu lỗi rồi bấm Save, dựng thử và xuất MP4 thực tế. Nội dung tệp xuất không đổi. Không chỉnh bộ dựng, quay hay xử lý mask.

**Tiếp theo:** Kiểm tra VoiceOver và thao tác bàn phím khi có bản macOS native. Chưa xác định các nút màu có phải điều khiển người dùng đã báo lỗi không.

**16/12 · Phase 4, 0.5.91 preview: giữ thao tác kéo thanh Zoom đúng vùng.** Kéo Độ phóng đại hoặc tiêu điểm ngang/dọc rồi đổi vùng, rời bảng Zoom, sửa dự án hoặc đi qua một lần khóa lưu/dựng sẽ hủy thao tác dở. Nhả chuột sau khi trở lại không ghi nhầm vùng hoặc thêm mục Undo. Một thao tác mới trên vùng đang chọn vẫn chỉnh được bằng chuột, phím hoặc nút ±.

**Kiểm định:** NSH Web/Linux đóng gói, bridge và FFmpeg thật với video tổng hợp. So với 0.5.90, ba ca đổi vùng khi giữ chuột giảm từ một yêu cầu ghi nhầm xuống không yêu cầu. Kiểm rời bảng rồi quay lại, đổi qua lại trước khi thả, xóa vùng làm dồn thứ tự, lưu thành công/lỗi, khóa dựng và Undo. MP4 đối chứng dài 3,40 giây, 102 hình ở 30 fps; bản sửa giữ nguyên từng byte sau khi thao tác cũ bị hủy. Tệp nguồn, bộ dựng, ghi hình và mask không đổi.

**Tiếp theo:** Thử thao tác Zoom bằng chuột, trackpad và VoiceOver trên ứng dụng macOS khi có máy kiểm thử. Không suy ra hiệu năng xem trước trên Mac từ kết quả Linux.

**16/12 · Phase 4, 0.5.92 preview: xuất SRT không tách nhầm câu ở dòng trống.**
Bỏ dòng trống và dòng chỉ có dấu cách hoặc tab bên trong từng câu của tệp
SRT để ứng dụng không đọc nhầm chúng thành ranh giới giữa hai câu. Mốc thời
gian qua đoạn cắt và đổi tốc độ giữ nguyên. Không đổi chữ trong dự án,
phụ đề gắn vào video hoặc cách đọc SRT hiện có. Tệp SRT xuất theo mốc video
đã dựng; nếu cần khớp hình khi nhập lại, dùng video nguồn có cùng các mốc đó.

**Kiểm định cần giữ:** NSH Web/Linux đóng gói với bridge thật, nguồn tổng hợp.
Thử sửa bằng bàn phím, xuất và nhập lại ở hai kích thước cửa sổ. So mốc
phụ đề, tệp dự án và video xuất; không suy ra kết quả trên macOS.

**16/12 · Phase 4, 0.5.93 preview: giữ focus bàn phím ở năm thanh chỉnh khung và webcam trên Web.**
Padding, Corners, Border, Camera size và Camera border giữ focus qua lần
tự lưu do chính thanh đó nhận phím. Khi đang lưu, phím và chuột không tạo
chỉnh sửa mới. Chuyển focus hoặc đổi thẻ không đưa tiêu điểm về chỗ cũ.

**Đã kiểm chứng:** NSH Web/Linux đóng gói ở 1180 × 780 và 1024 × 660;
phím mới sau lưu hoặc lỗi lưu, không tự gửi lại, thao tác chuột và chuyển dự
án cùng tên, Draft và MP4 dọc 9:16 trên nguồn tổng hợp. Hành vi Zoom và nguồn
xuất không đổi. Chưa kiểm chứng ứng dụng native hay VoiceOver trên macOS.

**16/12 · Phase 4, 0.5.94 preview: con trỏ và vòng click đổi cảnh đúng khung.**
Ở dự án có đoạn 1×, 2×, 0,5× rồi 1×, một khung đầu cảnh mới từng còn
con trỏ hoặc vòng click của cảnh trước. Bản này chọn đoạn theo mốc
nửa mở trên lưới khung xuất, không làm tròn điểm cắt về khung gần nhất.

**Kiểm định:** đối chiếu Draft và MP4 trên Web/Linux đóng gói với nguồn
60 Hz tổng hợp, test tách riêng hai công tắc, điểm cắt trùng khung
và lệch khung, giữ nguyên PCM và mốc hình nguồn. Không thay đổi mask,
ghi hình, lớp video gốc hay việc tính tuổi vòng click; chưa kiểm chứng
trên macOS.

**16/12 · Phase 4, 0.5.95 preview: không tạo đoạn cắt ảo khi tua bằng phím.**
Trong Source, nhấn → chín lần từ 3,40 giây phải đến đúng mép 3,70.
Trước đây sai số số học có thể bật Split tại mép; nếu giữ riêng đoạn
siêu ngắn vừa tạo, Draft và MP4 không dựng được âm thanh. Bản này cộng
số bước trước khi đổi sang giây, chỉ khi vị trí gốc đã nằm chính xác
trên lưới phím 1/30 giây. Không làm tròn thời gian gõ tay hoặc vị trí
ngoài lưới, không đổi Draft, dữ liệu đã lưu, mask hay bộ dựng.

**Kiểm định:** đối chiếu bản đóng gói Web/Linux ở 1.024 × 660 và 1.440 × 900
với nguồn tổng hợp 30 fps, thêm nguồn 60 fps để tách bước phím khỏi nhịp
nguồn. Kiểm Split hợp lệ, Cut, Trim qua hai khoảng trống, Undo/Redo và
luồng Draft/MP4. Chưa kiểm phím, ghi hình hay độ mượt native trên macOS.

**16/12 · Phase 4, 0.5.96 preview: nhập lại rồi xuất SRT ở mép cắt 1,14 giây.**
Chia video ở 1,14 giây nhưng giữ cả hai đoạn 1× thì mốc nguồn và mốc
video dựng vẫn trùng nhau. Bản cũ có thể đọc 1.140 mili giây hơi lệch do
cộng phần lẻ sau khi đổi đơn vị. Lần xuất lại nhầm đây là một mảnh phụ đề
quá ngắn. Bản này ghép số mili giây nguyên trước, rồi mới đổi sang giây.

**Kiểm định:** Web/Linux đóng gói với bridge thật, nguồn tổng hợp và phụ đề
tiếng Việt. Kiểm 1,14 giây, đối chứng 1,15 giây, quy tắc dòng trống và lỗi
không có chỗ đặt phụ đề 1 ms thực sự. Không đổi cách gộp dòng khi nhập,
điểm cắt đã lưu, bộ dựng, âm thanh hoặc mask. SRT xuất theo mốc video
đã dựng; nhập theo mốc nguồn, nên không dùng lại trên video gốc đã bị
bỏ đoạn hoặc đổi tốc nếu hai mốc không còn trùng. Chưa kiểm macOS native.

**16/12 · Phase 4, 0.5.97 preview: phụ đề đóng vào hình hiện đúng khung.**
Khi xem Draft hoặc xuất video, phụ đề ngắn có thể xuất hiện muộn một khung
hoặc mất hẳn vì định dạng trung gian chỉ có bước 10 mili giây. Bản này chọn
hai mốc trung gian theo lưới khung đầu ra và các tốc độ có trong editor.
Cue không chứa khung nào vẫn không hiện. Dự án với tốc độ tùy biến ngoài
editor giữ cách dựng cũ. Không thay mốc SRT, dữ liệu dự án, ảnh gốc, âm
thanh hoặc quy tắc che vùng nhạy cảm. Chưa kiểm macOS native.

**Kiểm định:** đối chiếu bản đóng gói Web/Linux với SRT tiếng Việt, Draft
30 fps và MP4 30/60 fps. Cue 66–266 ms xuất hiện tại các khung 2–7 và 4–15
(đếm từ 0); cue 2.031–2.034 giây hiện đúng một khung, còn cue giữa hai
khung không hiện. SRT xuất và PCM không đổi. Kiểm ảnh trước khi nén tại
24/30/60 fps với nguồn VFR và các đoạn đã chỉnh tốc độ: 305/309 khung giữ
nguyên từng byte, bốn khung đổi theo thời điểm chữ; vùng đã che không đổi.

**16/12 · Phase 4, 0.5.98 preview: không đổi điểm Zoom khi bấm phím trên khung hình.**
Khi chọn một đoạn Zoom, Enter hoặc Space không có tọa độ chuột. Bản Web
cũ có thể lưu nhầm góc trên trái. Bản này bỏ khung đặt điểm Zoom khỏi
thứ tự Tab và bỏ qua lần kích hoạt bàn phím ở đó. Vẫn chỉnh được bằng
hai thanh Horizontal focus, Vertical focus hoặc đặt điểm bằng chuột/chạm.

**Kiểm định:** Web/Linux đóng gói với video tổng hợp, Tab/Enter/Space,
phím tua và phát bình thường, chuột/chạm gần gốc tọa độ. So Draft/MP4,
Undo và lần chỉnh tiếp theo. Không thay bộ dựng, mask, hoặc đường xử lý
native. Chưa kiểm macOS native.

**16/12 · Phase 4, 0.5.99 preview: phản hồi Copy path thuộc đúng lần xuất.**
Kết quả sao chép đến trễ không đổi trạng thái của dự án khác hoặc làm mất đường dẫn của lần xuất mới. Nếu lần sao chép hiện tại bị từ chối, đường dẫn vẫn chọn được và có thể bấm Copy path để thử lại. Không ghi lại clipboard khi đổi dự án; không đổi tệp nguồn, Draft, mask hay bộ dựng.
**Cách kiểm:** Với hai dự án tổng hợp trong NSH Web/Linux, cho clipboard trả lời chậm sau khi đổi dự án và sau hai lần xuất liên tiếp trong cùng dự án. So sánh trạng thái/đường dẫn, số lần gửi xuất, hình đã giải mã, mốc khung hình và PCM với 0.5.98; đối chiếu việc chọn đường dẫn và sao chép lại khi còn ở cùng kết quả xuất. Chưa kiểm clipboard hay giao diện native với macOS.

**16/12 · Phase 4, 0.5.100 preview: phục hồi trạng thái tạo phụ đề cục bộ.**
Nếu mất phản hồi sau khi bridge nhận lệnh, editor chỉ lấy lại kết quả khớp dự án và đúng yêu cầu đã gửi. Không tự chạy lại. Nếu chưa xác nhận được, editor tạm khóa việc ghi đè và hướng dẫn mở lại từ Projects; yêu cầu đến muộn với phiên dự án cũ bị từ chối. Giữ bản nháp SRT chưa nhập, không tự ghi đè hay xóa tệp nguồn.
**Cách kiểm:** Dùng bản Web trên Linux và một bộ phát SRT thử nghiệm hoàn toàn cục bộ với mic tổng hợp; so xác nhận bình thường, phản hồi thất lạc trước/sau khi bridge nhận, mở lại dự án và lệnh tới muộn. So khung hình/PCM của bản dựng sau khôi phục và Undo/Redo. Đây không phải kiểm thử độ chính xác nhận dạng Whisper hoặc macOS native.

**16/12 · Phase 4, 0.5.101 preview: hướng dẫn khi dự án chưa lưu được.**
Nếu một thư mục tên `project.json` chặn thao tác lưu, Stillframe hướng dẫn giữ ứng dụng mở, dời thư mục chặn ra khỏi dự án rồi bấm **Save** lại. Lỗi ghi chưa xác định cũng không hiện đường dẫn nội bộ. Không tự dời tệp, thử lưu lại, bỏ phần chưa lưu hay thay đổi Undo/Redo. Thông báo hết dung lượng và các đường xử lý xuất/phát giữ nguyên.
**Cách kiểm:** Chặn thật việc ghi đè trong dự án tổng hợp bằng thư mục trùng tên, rồi so bản Web/Linux trước/sau khi lưu nội dung và đổi tên. Kiểm trạng thái bận, chi tiết lỗi, thử lại bằng Save, bản dựng, MP4 và âm thanh. Chưa kiểm hệ thống tệp macOS.

**16/12 · Phase 4, 0.5.102 preview: lấy mốc đo độ đều của video quay gốc.**

**Ưu tiên:** Độ mượt của video quay gốc, đặc biệt khi cuộn nhanh hoặc kéo cửa sổ. Giữ nguyên hệ thống/mic và đồng bộ hình–tiếng. Nhận dạng giọng nói cục bộ chỉ bảo trì cơ bản; không đổi mặc định theo mẫu thử nhỏ.

**Đã làm:** Thêm lệnh chẩn đoán tùy chọn, chỉ đọc mốc thời gian trong `screen.mov` sau khi dừng quay, theo mốc 30/60 fps được chọn lúc quay. Đo khoảng cách trung bình, lớn nhất và vị trí của khoảng lớn nhất; vùng đứng yên do người kiểm đánh dấu được báo riêng. Không chạy trong lúc quay, không đổi UI, cài đặt ghi, mask, Draft hay export. Mốc đầu của track âm thanh trong tệp không phải phép đo độ lệch hình–tiếng thực tế.

**Còn lại:** Đo cùng cảnh cuộn/kéo trên Mac thật, lặp 60 fps và 30 fps ở cùng kích cỡ, tách đoạn đứng yên và đo hình/tiếng bằng tín hiệu mốc. Chưa kiểm ScreenCaptureKit hoặc xác nhận độ mượt trên Mac. Chỉ đổi luồng ghi khi phép đo cho thấy điểm nghẽn và cách sửa giữ nguyên hình, tiếng và mốc thời gian.

**16/12 · Phase 4, 0.5.103 preview: kiểm tra nhịp của bản quay gốc ngay trong Source.**

**Đã làm:** Trong **Source → Motion**, chọn In/Out của đoạn đang chuyển động (tối đa 30 giây), chọn mục tiêu 30/60 fps đã dùng lúc quay rồi bấm kiểm tra. Xem khoảng trung bình, khoảng lớn nhất và đi tới vị trí đó. Đo từ track màn hình đã lưu; không render, xuất, tự lưu hay đọc mic. Kết quả cũ không theo sang dự án, vùng, đồng hồ hoặc lựa chọn fps khác. Đoạn đứng yên có thể giữ nguyên hình lâu; đây không phải đếm khung hình rớt.

**Còn lại:** Ưu tiên kiểm tra quay thật khi kéo cửa sổ/cuộn nhanh trên macOS; cân nhắc lựa chọn quay 1080p60 riêng khi đo lặp lại cho thấy tải ở độ phân giải cao. Chưa kiểm chứng trên Mac; không đổi luồng quay, cấu hình mặc định, thời gian hình–tiếng, giao diện nhận dạng âm thanh, mask, hoặc tốc độ Draft.

**16/12 · Phase 4, 0.5.104 preview: bộ đếm cục bộ cho phiên quay kiểm thử.**

**Đã làm:** Bật riêng bằng `STILLFRAME_CAPTURE_FLOW=1` mới ghi nhóm số đếm `screenFlow` vào metadata hiện có. Tách khung thật đã ghi, khung giữ lúc đứng yên/cuối phiên, bộ ghi chưa sẵn sàng và khung thật đến sau bị từ chối bởi mốc của một khung giữ. Không ghi từng khung, âm thanh, đường dẫn hoặc dữ liệu nhận dạng. Tắt cờ thì không có nhóm số đếm mới. Không đổi lịch ghi, thứ tự kiểm tra, lọc nguồn, mask, màu, phần thu tiếng, dừng/lưu hay giao diện.

**Còn lại:** Thử các phiên đối chứng cuộn nhanh và kéo cửa sổ ở 30/60 fps trên Mac với mốc hình/tiếng. Chưa biết cơ chế mô phỏng khung giữ có xảy ra khi quay thật hay không. Chỉ cân nhắc 1080p60 riêng hoặc thay cách xử lý thời điểm ghi sau khi đo được điểm nghẽn; không đổi mặc định theo số liệu Linux.


**16/12 · Phase 4, 0.5.105 preview: xem chuyển động của bản đã dựng ở 60 fps khi cần.**

**Đã làm:** Trong **Motion → Edited motion**, chủ động bấm **Render Draft · 60 fps** để dựng ở kích thước Draft hiện có. Bản Draft thường vẫn 30 fps, không tự dựng lại. Đây không phải tốc độ quay hay tùy chọn fps khi xuất MP4. Nút kiểm tra nhịp hình Source vẫn chỉ đọc track gốc. Khi đổi profile mà bản mới lỗi, chỉ giữ bản trước nếu đúng dự án, cùng nội dung đã lưu và các tệp nguồn vẫn không đổi.

**Đã kiểm trên Linux:** Nguồn cuộn/kéo nhanh 1080p tổng hợp, cắt 0,4 giây: Draft 60 có 336/336 khung đúng thứ tự và mốc thời gian; âm thanh giải mã trùng Draft 30. Bản Draft 30 mặc định vẫn trùng từng byte với 0.5.104 trên mẫu. Phụ đề qua đoạn cắt hiển thị đúng mốc; vùng Sensitive che đặc không lộ dấu thử, kể cả ở các mốc mất dấu trong bài thử. Ở kích thước Draft 960 × 540, ba cặp lượt xen kẽ cho thời gian trung vị 1,04 → 1,51 giây trên mẫu nguồn 1080p; bản 60 fps có thể mất nhiều thời gian/dung lượng hơn.

**Còn lại:** Kiểm tra lựa chọn mới trên macOS. Không tuyên bố tăng độ mượt khi ghi; ưu tiên tiếp theo vẫn là đo quay thật 30/60 khi cuộn nhanh/kéo cửa sổ, với mốc hình/tiếng riêng. Không đổi thiết lập Capture, mask hay nhận dạng âm thanh.

**16/12 · Phase 4, 0.5.106 preview: phân biệt cảnh báo bộ ghi chưa sẵn sàng với mất hình thật.**

**Đã làm:** Cảnh báo chỉ nêu các lượt ghi hình (có thể gồm khung giữ) hoặc gói âm thanh bị bỏ qua, và nhắc xem/nghe lại phần tương ứng. Không suy ra cần hạ xuống 30 fps từ một số gộp có thể chỉ do khung giữ cuối phiên. Không đổi bộ đếm, metadata, nhịp thu hình/tiếng, thời điểm dừng, bộ ghi hay thiết lập mặc định.

**Đã kiểm trên cloud:** Replay Swift ở 60 fps mô phỏng kết thúc trước/sau đúng một tick. Ở ca bộ ghi không nhận khung giữ cuối, vẫn nhận đủ 3 hình thật và 3 mốc âm thanh nhưng bản cũ khuyên 30 fps. Kiểm cả ca thật sự từ chối lượt ghi hình, audio-only và ca gộp. Các mốc hình/tiếng, kết quả khi tắt/bật thống kê và metadata giữ như cũ. Chưa xác nhận tình huống này xảy ra khi quay macOS thật.

**17/12 · Phase 4, 0.5.108 preview: kiểm tra lại NSH trước khi mở Stillframe.**

**Đã làm:** Setup và trình khởi chạy cùng yêu cầu NSH 0.9.x. Nếu NSH đã lưu bị thay bằng 0.10 ở đúng đường dẫn cũ, Stillframe báo phiên bản và dừng trước khi đóng gói giao diện hoặc mở dự án. Bản 0.9.0 ở thư mục riêng vẫn dùng được song song NSH 0.10 của ứng dụng khác. Không tự đổi công cụ, tải hay sửa dữ liệu.

**Đã kiểm trên cloud:** Dùng hai CLI Longbridge 0.9.0 và 0.10.0 ở đúng đường dẫn đã lưu; kiểm đường gọi của Python launcher đến trước lệnh đóng gói macOS, trường hợp NSH mất hoặc lỗi đọc phiên bản, và Web đóng gói với 0.9.0. Chưa mở từ Finder hay chạy phần quay macOS thật. Không đổi mask, tiếng, nhận dạng, bộ dựng hoặc nhịp quay.

**17/12 · Phase 4, 0.5.109 preview: giữ khung đầu của một đoạn đã trim.**

Với một đoạn màn hình đã trim và không có mask, bộ dựng so mốc bắt đầu trên lưới nguyên microgiây đã có. Trên nguồn tổng hợp 60 Hz, đoạn giữ từ 0,45 đến 4,95 giây trước đây thay khung đầu bằng bản lặp của khung sau, dù đủ 270 khung. Bản này giữ đúng khung đầu trong Draft 60 và MP4 60. Không đổi điểm kết thúc, mốc xuất, âm thanh, phụ đề, con trỏ, cách xử lý webcam hoặc mask. Không thêm lượt đọc hay dựng.

**Còn lại:** xác minh hiệu năng, quay và phát trên macOS thật. Đây là sửa lấy mẫu khi dựng, không phải cải tiến tốc độ quay hay mặc định ghi.

**17/12 · Phase 4, 0.5.110 preview: giữ vị trí Source khi Draft 60 hoàn tất.**

Gõ mốc hợp lệ và bấm **Go** trong Source khi đang dựng Motion Draft 60 sẽ giữ hình gốc tại mốc mới nhất. Bản Draft sẵn sàng để mở, nhưng không tự chuyển người đang kiểm tra Source về đầu phim. Nếu không có chỉ dẫn mới, Draft 60 đầu tiên vẫn tự mở như cũ. Không đổi Draft 30, điểm cắt, cách dựng hoặc phần quay.

Đối chiếu trên NSH Web/Linux bằng hai đoạn liền nhau 1× và 0,5×, với ô nhập thời gian và hình gốc mang mã riêng: giữ đúng mốc mới nhất trong khi dựng, sau đó mở Draft theo đúng đồng hồ đã chỉnh. Kiểm macOS, thiết bị quay và hiệu năng ghi vẫn là việc riêng.

**17/12 · Phase 4, 0.5.111 preview: không giành lại trình phát Source (Web).**

Khi Motion Draft 60 đầu tiên sẵn sàng, vẫn phát hình gốc nếu người dùng đã bấm Play và hình thực sự tiến lên; nếu vừa kéo và thả Seek, vẫn giữ mốc đã chọn. Bản Draft đã sẵn sàng để mở bằng nút Draft. Nếu người dùng chỉ chờ, thao tác bị hủy, không đổi vị trí, hoặc lệnh Play không chạy, bản Draft vẫn tự mở như trước. Không đổi Draft 30, luồng thu, bộ dựng hay lịch phát.

Kiểm trên Chromium/NSH 0.9 bằng dữ liệu tổng hợp: Play chuột/phím Space, tua bằng chuột/phím và hủy kéo; phát thật sát lúc phản hồi hoàn tất; từ chối lệnh phát, không tiến hình và phản hồi tới sau khi mở dự án khác. macOS và nguồn ghi thật vẫn chưa được xác minh.

**17/12 · Phase 4, 0.5.112 preview: ghi rõ FPS dành cho MP4.**

Trên thanh công cụ, tùy chọn 24/30/60 fps có chữ **MP4** ngay trên giá trị.
Người xem không cần mở menu để phân biệt FPS xuất với mục tiêu của Motion
check, tốc độ Draft hoặc FPS lúc quay. Không đổi kích thước ô, nhãn trợ năng
hay cách lưu của bất kỳ lựa chọn nào. Khi xem Source, chọn FPS xuất chỉ đổi
giá trị của bộ chọn MP4, không tua, lưu hoặc dựng.

**Kiểm định:** So bản đóng gói NSH 0.9 Web/Linux trước và sau ở 1000 × 660
và 1440 × 900. Kích thước ô tiêu đề và các bộ chọn bên cạnh không đổi.
Các mục 24/30/60 fps và nhãn trợ năng giữ nguyên. Không kiểm macOS hoặc
thay đổi bộ ghi, Draft, kết xuất, mask hay âm thanh.

**18/12 · Phase 4, 0.5.113 preview: đọc được mục tiêu 30/60 fps trong Motion.**

Nút 30 và 60 fps trong **Source → Motion** báo rõ nút nào đang được chọn cho
công nghệ hỗ trợ. Chọn bằng chuột, Tab rồi Space hoặc Enter như trước. Khi mở
lại Motion, chưa có mục tiêu và nút **Check motion** vẫn khóa cho đến khi chọn.
Không đổi cách kiểm tra nhịp hình, vị trí phát, Draft, FPS xuất hay FPS quay.

Kiểm trên bản Web/Linux đóng gói bằng NSH 0.9 ở 1000 × 660 và 1440 × 900.
Còn lại: xác minh VoiceOver và thao tác quay/kéo cửa sổ thật trên macOS;
không suy ra từ bài thử phát video tổng hợp trên Web.

**18/12 · Phase 1, 0.5.114 preview: thấy phạm vi System audio trước khi quay.**

Khi đã bật **System audio**, **Region** nhắc rằng chỉ ảnh được cắt, tiếng
vẫn có thể gồm âm thanh bên ngoài vùng chọn; **Window** nhắc có thể thu tiếng
từ cửa sổ khác của cùng ứng dụng. Không hiện lời nhắc ở Display hoặc khi
chưa có nguồn phù hợp. Tiếng hệ thống mặc định tắt, mic vẫn là lựa chọn
riêng; bộ ghi và dữ liệu gửi khi bắt đầu không đổi.

Đối chiếu bản NSH 0.9 Web/Linux ở 1.000 × 660 và 1.440 × 900 bằng danh sách
nguồn thử tổng hợp và bridge không có quyền ghi. Còn lại trên Mac: kiểm
VoiceOver và kiểm chính phạm vi tiếng của Region/Window bằng âm thử tách
biệt, đồng thời giữ bài kiểm riêng cho tốc độ quay khi cuộn hoặc kéo cửa sổ.

**18/12 · Phase 1, 0.5.115 preview: báo rõ tệp quay gốc còn giữ khi hết chỗ lưu dự án.**

Nếu bộ ghi báo đã hoàn tất, bridge thấy video màn hình và đọc được metadata,
nhưng hết dung lượng hoặc hạn mức khi lưu dự án sau Stop, Stillframe nêu rõ
chưa tạo được dự án chỉnh sửa và chỉ đúng thư mục quay vừa kết thúc. Không
đổi sang dự án cũ, không tự mở, xuất hay bắt đầu lần quay khác. Không hiện
lời nhắc này nếu bộ ghi báo lỗi hoặc thiếu metadata từ lần quay.

Kiểm trên bridge thật trong Cloud bằng video tổng hợp và lỗi ghi mô phỏng
chỉ ở lần lưu dự án; không làm đầy đĩa. Còn lại: xác minh lỗi lưu và thao tác
Stop trên macOS thật; tệp gốc không phải video xuất đã áp dụng mask.

**18/12 · Phase 4, 0.5.116 preview: giải thích giới hạn In/Out của Motion check.**

Motion check chỉ tính khoảng cách khi cả hai mốc khung hình nằm trong In/Out.
Nếu một đầu nằm ngoài vùng chọn, kết quả không tính khoảng đó. Khi xem một
đoạn khựng, nới In/Out để có mốc trước và sau đoạn nghi ngờ.

Trên NSH 0.9 Web/Linux, ca tổng hợp có một khoảng 500 ms: vùng bắt đầu bên
trong khoảng đó cho 0 trên 14 khoảng dài; nới In cho 1 trên 16, đúng với mốc
gói hình đọc riêng bằng FFprobe. Không đổi phép đo, nút Go to, cách quay hay
kết xuất. Đây không phải số khung rớt hoặc kiểm định quay thật trên Mac.

**19/12 · Phase 4, 0.5.117 preview: hiển thị tiến độ Draft đúng với thông tin đang có.**

**Đã làm:** Khi Draft đang dựng nhưng bộ dựng chưa trả tiến độ thật, thanh trạng thái hiện “Rendering preview…”, không hiện “0%”. Các phần trăm đo được, thông báo sẵn sàng hoặc lỗi giữ nguyên. Không thêm phép ước lượng, không đổi nhịp hỏi trạng thái, bộ dựng, đường xuất video, mask hay pin NSH.

**Kiểm:** NSH 0.9 Web/Linux, video tổng hợp 60 khung/s có tiếng; đoạn muộn [24,30) giây đi qua nhánh tua nhanh, đối chứng [0,24) giây có phần trăm thật. So đầu ra theo byte, thứ tự khung, mốc thời gian và PCM; kiểm lỗi rồi bấm thử lại trong bộ kiểm giao diện. Chưa kiểm đóng gói hay quay thật trên macOS.

**Tiếp theo:** Khi có máy Mac cloud được phép, kiểm thông báo trong app native cùng các bước quay chuyển động và xuất. Chưa đổi pin NSH.

**20/12 · Phase 4, 0.5.118 preview: giữ mốc Source khi dùng nút tua trong lúc chờ Draft 60.**

**Đã làm:** Trên Web, khi dùng nút −1 s, +1 s, Prev cut hoặc Next cut và
vị trí Source thực sự đổi trong lúc chờ Draft 60, bản dựng sẵn sàng không
tự đổi trình phát và nhảy về đầu. Người dùng vẫn có thể mở Draft 60.
Nếu không có thao tác mới, bản Draft đầu tiên tự mở như trước.

**Kiểm:** Gói NSH 0.9 và Chromium trên Linux với video tổng hợp qua phần
cắt và đổi tốc. So khung giải mã của Source trước và sau phản hồi Draft thật,
đối chiếu Draft và MP4 theo khung, mốc thời gian và tiếng. Không đổi bộ dựng,
phép tua chung, Draft thường, ghi hình, mask hay pin NSH.

**Tiếp theo:** Kiểm thao tác native và độ mượt khi quay thật trên máy Mac
cloud được phép; bài thử trên Web không thay cho kiểm trên AppKit.

**20/12 · Phase 4, 0.5.119 preview: giữ mốc Source khi tua bằng bàn phím.**

**Đã làm:** Trên Web, khi vùng phát đang nhận phím, mũi tên trái/phải
và Shift + mũi tên giữ mốc Source mới nếu Draft 60 vừa hoàn tất.
Giữ nguyên bước tua 1/30 giây và bước một giây. Bấm ở mép mà không đổi
mốc hoặc bấm mũi tên trong ô nhập không giữ Source thay người dùng.

**Kiểm:** NSH 0.9 và Chromium trên Linux, dữ liệu tổng hợp qua phần cắt và
đổi tốc. Tab đến vùng phát, đọc khung hình thật trước và sau phản hồi
Draft; thử cả hai chiều, chọn chữ trong ô nhập và đối chiếu việc Draft tự
mở. Draft và MP4 60 fps không đổi. Không đổi mask, bộ dựng hay pin NSH.

**Tiếp theo:** Kiểm phím và quay chuyển động thật trên máy Mac cloud được
phép. Bài kiểm Web không xác minh AppKit hay tốc độ quay trên macOS.

**20/12 · Phase 4, 0.5.120 preview: không đưa con trỏ đi trước khi dữ liệu thưa.**

**Đã làm:** Khi hai vị trí con trỏ được ghi cách nhau hơn 150 ms, Smoothing
không kéo con trỏ về phía vị trí mới trước mốc ghi. Giữ nguyên nội suy
giữa các mẫu gần nhau, vị trí vào lúc click và vòng nhấn. Không đổi mức
Smoothing mặc định, bộ ghi, zoom, mask hay pin NSH.

**Kiểm:** Draft 60 và MP4 trên NSH 0.9 Web/Linux, nguồn tổng hợp: con trỏ
giữ vị trí cũ qua khung 59 và đến vị trí mới ở khung 60, vòng nhấn đúng
mốc. Kiểm cả mẫu sít, ẩn con trỏ, điểm cắt, thứ tự hình, thời gian và PCM.

**Tiếp theo:** Kiểm trên video quay thật ở máy Mac cloud được phép; bài
thử này không đo độ trễ con trỏ khi quay hoặc hiệu năng phát trên macOS.

**20/12 · Phase 4, 0.5.121 preview: webcam tránh che cú nhấp trên đường di chuyển.**

**Đã làm:** Với một đoạn 1× không zoom hoặc mask, khi bật vòng nhấn và
webcam chỉ đi sang góc bên rồi quay lại, ứng dụng có thể bắt đầu lượt đi
sớm hơn tối đa 260 ms để tránh che một cú nhấp khác. Vẫn giữ cùng đường
đi, độ êm, nhịp quay về và vị trí đã chọn; nếu không có đường đi sớm
an toàn trong giới hạn này thì giữ cách cũ. Không đổi bộ ghi, âm thanh,
mask, con trỏ hoặc pin NSH.

**Kiểm:** NSH 0.9 Web/Linux với video tổng hợp: xem trước Draft 60 và xuất
MP4 giữ cả hai vòng nhấn nhìn thấy, cùng thứ tự hình, PTS và PCM. Đối
chiếu cú nhấp đơn, đoạn cắt, zoom, trường hợp không thể dời và Undo.

**Tiếp theo:** Kiểm webcam và chuyển động khi quay thật trên máy Mac
cloud được phép. Kiểm thử này không đo độ mượt phát hoặc quay trên Mac.

**21/12 · Phase 4, 0.5.122 preview: không đọc thừa khi chỉ chia clip.**

**Đã làm:** Với Motion Draft 60 fps ở cuối nguồn H.264 đủ điều kiện,
một phần chia liền kề ở 1× không làm mất đường tua nhanh nếu vẫn chỉ còn
2–8 đoạn thực sự cần đọc. Chỉ áp dụng cho dự án không mask, zoom, phụ đề,
webcam hay mic riêng; nếu có dữ liệu con trỏ, phải tắt cả con trỏ lẫn vòng
nhấn. Giữ nguyên điểm chia trên timeline, giới hạn tám đoạn thực, xác minh
điểm giải mã, cách đọc tiếng, đường quay về và xuất MP4 thủ công.

**Kiểm:** NSH 0.9 Web/Linux với nguồn 1080p/60 tổng hợp 50 giây, ba lượt
xen kẽ của mỗi bản. Sau Split ở giây 45,1, thời gian FFmpeg trung vị
1,181 → 0,453 giây, CPU 5,337 → 1,626 giây CPU, từ thao tác đến Draft sẵn
sàng 1,506 → 1,262 giây. Draft 60 và MP4 ở từng định dạng trùng từng byte
giữa hai bản, mỗi tệp 120 khung đúng mốc và cùng tiếng stereo. Đối chứng
chín đoạn thực vẫn đọc tuần tự.

**Tiếp theo:** Đo Draft dài với nguồn nặng hơn trên máy cloud được phép
khi có nhu cầu. Kết quả này không đo độ mượt phát hoặc quay trên macOS.

### 23/12 · 0.5.123 preview: giữ khung đầu của đoạn có che kín

**Đã làm:** Với nhiều đoạn và chỉ có che đặc cố định, dùng mốc nguyên
ở duy nhất mép vào đầu tiên của lớp hình màn hình. Sai số khi so sánh
theo giây ở mốc 0,2 có thể bỏ khung #12 và lặp #13. Không đổi mép Out
loại trừ, mốc các đoạn sau, cách đổi tốc độ, thứ tự hay hai lượt phủ
mask. Webcam, âm thanh, đoạn đơn và mask theo dõi hoặc không che đặc
giữ đường xử lý cũ.

**Kiểm:** Đối chiếu dữ liệu tổng hợp trên NSH 0.9 Web/Linux. Draft60 và
MP4 giữ đúng khung đầu trong ca đã tái hiện, không đổi mốc hình, webcam
hay PCM. Có đối chứng 30/60 fps, mép vào liền kề, đoạn ngắn, VFR, vùng
che đúng lúc bắt đầu và vùng đối chứng không che. Đây không phải phép
đo độ mượt ghi hình trên macOS.

**Tiếp theo:** Dùng máy Mac được phép để đo quay và đồng bộ khi cuộn
hoặc kéo cửa sổ nhanh. Chưa tối ưu tracker trong đợt này.

### 23/12 · 0.5.124 preview: giữ mốc khi bấm lane trong lúc dựng Draft 60

**Đã làm:** Trên Web, bấm lane Video hoặc Text để tua Source trong khi
Motion Draft 60 đang dựng sẽ giữ Source và khung vừa chọn khi Draft sẵn
sàng. Vẫn có thể bấm Draft để xem bản dựng. Không đổi cách chọn vùng,
chọn phụ đề, Draft thường, renderer, mask hay pin NSH.

**Kiểm:** NSH 0.9 Web/Linux, clip tổng hợp có mã khung và tiếng stereo,
có đoạn bỏ giữa. Kiểm click thật và một phản hồi preview bị giữ; đối
chiếu Source trước/sau, mở Draft thủ công, mã hình/PTS và PCM của MP4.

### 24/12 · 0.5.125 preview: xuất bản sao thiếu mic đã chủ động tắt

**Đã làm:** Nếu bản sao dự án chỉ thiếu tệp `mic.m4a`, hạ Microphone
trong Mix về 0% rồi chủ động dựng Draft hoặc xuất. Phần tiếng hệ thống
giữ nguyên. Khi muốn dùng mic lại, khôi phục đúng tệp trước khi tăng mức.
Không sửa tham chiếu, không tự thử lại, không bỏ qua nguồn đang bật hay
tệp sai định dạng. Tệp xuất không được ghi đè đường dẫn bản ghi.

**Đã kiểm:** Bản NSH Web/Linux đóng gói với video và tiếng tổng hợp.
Draft 60 và MP4 giữ đúng 186 khung và mốc 60 fps, 148.800 mẫu stereo,
dấu âm lệch tối đa một mẫu. Đầu ra trùng từng byte với đối chứng còn
tệp mic nhưng đã tắt, cả khi có che đặc. Draft thường 93 khung trùng bản
đối chứng. Với Draft theo cấu hình, nếu lần kiểm cuối thấy tệp mic đã
xuất hiện hoặc biến mất thì không công bố bản đó.

**Tiếp theo:** Kiểm bản sao thiếu mic, tắt mic và khôi phục tệp trên
macOS thật khi có môi trường. Chưa kiểm AppKit, quyền mic hay quay thật.

### 24/12 · 0.5.126 preview: giới hạn khung Draft Original ở dự án cũ

**Đã làm:** Dự án cũ thiếu kích thước nguồn đã ghi vẫn dựng Original bằng
kích thước thực bộ dựng đọc được, với cạnh dài tự động 960 px như Draft
thường. Trước đây, ca này dùng mặc định xuất 1920 px. Giữ cách làm tròn
số chẵn, đệm mép ngắn ít nhất 64 px, kích thước chỉ định rõ, bản xuất
MP4/GIF và hình học lớp nguồn; không sửa metadata, tracker hay đồng hồ.

**Đã kiểm:** Với video tổng hợp ngang/dọc, dự án thiếu thông tin kích
thước từ 1920×1080 / 1080×1920 về 960×540 / 540×960 ở cả Draft 30 và 60;
giảm 75% số pixel mỗi khung dựng, không phải đo tăng tốc trên Mac.
So với dự án đối chứng có kích thước nguồn đã ghi, Draft trùng từng
byte ở kích thước chuẩn; bản MP4 đầy đủ không đổi. Đối chiếu 162 khung
60 fps đúng mã và PTS, 81 khung Draft 30 cùng tham chiếu, stereo
129.600 mẫu trình chiếu ở 48 kHz; vùng che đặc thử nghiệm giữ đen.

**Tiếp theo:** Trên máy Mac được phép, thử mở dự án cũ và so tài nguyên,
độ mượt Draft; không thay độ phân giải xuất hoặc mặc định ghi hình.

### 24/12 · 0.5.127 preview: lấy mẫu đều khi xuất H.264 30 fps

**Đã làm:** Với hiệu ứng màu Natural, dự án chỉ có nguồn màn hình H.264
MOV/MP4 đúng chiều (cho phép tiếng hệ thống nhúng), bắt đầu ở 0 và chỉ
có các đoạn giữ lại 1× có mép cắt khớp lưới
30 Hz lẫn mốc nguyên microsecond như Draft cũ, xuất MP4 H.264 30 fps
dùng cùng lưới thời gian dựng 60 Hz trước lần lấy mẫu cuối. Ba mức
chất lượng MP4 vẫn giữ chính sách encoder; không suy ra tốc độ nguồn từ
FPS trung bình. Nguồn VFR vẫn đi qua bước chiếu PTS thực lên 60 Hz.
Không đổi thu hình, Draft, bản xuất 24/60 fps, HEVC, đoạn khác tốc độ,
mask, webcam, mic riêng, con trỏ, zoom, phụ đề hay màu Mono/Warm.

**Đã kiểm:** NSH Web/Linux với nguồn tổng hợp 60 fps, hai đoạn cách nhau:
bản cũ có 30/81 khung lấy sai mã so với thời gian dựng ở cả Balanced
và High, dù PTS đúng. Bản mới 81/81 mã đúng, cả 79 bước trong đoạn đều
tiến hai tick. Nguồn PTS không đều: 28 sai về 0; giữ các lần lặp hợp
lệ từ nguồn. Draft 30 và MP4 60 trùng byte, stereo 129.600 mẫu trình
chiếu và hai dấu âm không đổi. Vùng che đặc đối chứng giữ nguyên.

**Tiếp theo:** Kiểm video chuyển động nhanh quay trên Mac được phép,
đo từng khung và A/V trước khi xét mở rộng sang hiệu ứng/nguồn khác.
Không nói đây là phép đo tốc độ xuất hoặc độ mượt quay native.

### 24/12 · 0.5.128 preview: giữ tiếng cực ngắn khi đổi tốc độ 4×

**Đã làm:** Sau khi chỉ cắt phần tiếng được giữ, thêm mẫu số 0 làm ngữ
cảnh cuối cho hai lượt đổi tốc độ trong các đoạn đúng 4×, tối đa 1.600
mẫu nguồn đã quy về 48 kHz và 400 mẫu đầu ra. Giới hạn tối đa tám đoạn
âm thanh thực mỗi track, mỗi đoạn thêm 9.600 mẫu số 0; nếu vượt ngưỡng
giữ đường cũ. Không đọc tiếng từ đoạn đã bỏ, không đổi số mẫu cuối,
cách ghép, chỉnh âm lượng, clock hình hoặc mask. Hiệu ứng lọc/chuẩn hóa
sau đó vẫn dùng chính sách hiện có.

**Đã kiểm:** NSH 0.9 Web/Linux, chọn thật đoạn 1/30 giây và 4×. Bản cũ
cho 400 mẫu tiếng ở đoạn này bằng 0 dù có tín hiệu nguồn. Bản mới khôi
phục tín hiệu thử (RMS xấp xỉ 12.361 theo PCM16); tiếng ở phần đã bỏ
đối chứng vẫn bằng 0. Draft60 và MP4 có hình giải mã trùng bản cũ,
PTS và số mẫu không đổi; hai dấu âm ở xa trùng từng mẫu, Undo khôi
phục từng byte. Tiếng hệ thống 44,1/48 kHz, mic AAC và đoạn im lặng
có đối chứng. Không phải phép nghe thật hay bảo đảm mọi tiếng cực ngắn
đều giữ nguyên khi đổi tốc độ.

**Tiếp theo:** Thử thu và dựng lời nói/cú nhấp thật trên Mac được phép,
đánh giá âm thanh khi bật lọc/chuẩn hóa và đo tài nguyên trước khi mở
rộng ngưỡng. Chưa sửa bộ ghi, tracking mask hay nhịp hình của đoạn lẻ.


### 24/12 · 0.5.129 preview: nhịp Draft và MP4 khi đã tắt cả hai hiệu ứng con trỏ

**Đã làm:** Mã quay native vẫn lưu events.json ngay cả khi không dùng
hiệu ứng con trỏ. Cho bản dựng đủ điều kiện của 0.5.87/.88/.127 sử dụng
lưới thời gian 60 Hz đã có khi dự án chỉ có màn hình và tệp sự kiện,
và cả Show cursor lẫn Click highlights là false rõ ràng. Vẫn kiểm tra
đường dẫn tệp trước khi dựng; không đọc nội dung sự kiện khi hai nút
tắt (như trước). Điều kiện 30 fps H.264, đoạn rời đúng 1×, biên cắt
trùng 30 Hz, microgiây, mốc đầu và hướng hình như trước. Không mở rộng
phạm vi cho hiệu ứng con trỏ đang bật, camera, mic, mask, zoom, phụ đề,
HEVC, tua nhanh hay các màu xuất tay đã bị loại.

**Kiểm:** Dữ liệu tổng hợp 60 fps với ba đoạn rời và tệp sự kiện
không rỗng. Đối chứng .128 thiếu tham chiếu sự kiện có đủ 36/36 mã
khung đúng, còn khi gắn metadata dù cả hai hiệu ứng đã tắt, 25/36 mã
lấy lệch trong Draft30 và MP4 30. NSH Web/Linux qua thao tác tắt hai
nút thật: bản mới đúng 36/36 mã ở cả hai đầu ra, Draft60 vẫn đúng
72/72. Các mốc PTS và PCM giải mã ở cả chín cặp đầu ra đều trùng
bản cũ, 57.600 mẫu tiếng khai báo, gồm dấu âm giữ lại và dấu đã bỏ.
Các điều kiện hiệu ứng đang bật, chỉ bật click, Undo và vùng che đặc
đối chứng trùng từng byte; vùng che lấy mẫu không lộ dấu thử. Nhánh
có mask giữ nguyên cả hạn chế lấy mẫu vốn có. Hồi quy kiểm CFR và
VFR (kể cả FPS trung bình đúng 60), các màu Draft trong phạm vi cũ,
tệp thiếu và việc vẫn đọc sự kiện khi bật hiệu ứng.

**Tiếp theo:** Kiểm chuyển động cuộn/kéo thực tế trên Mac được phép,
so nguồn có hiệu ứng con trỏ đang bật trước khi xét điều kiện mới.
Không thay đổi thu hình, tracker, đồng hồ âm thanh, hoặc kết luận
tăng tốc xuất/độ mượt native từ phép thử Linux.


### 24/12 · 0.5.130 preview: khớp hình với con trỏ/cú nhấp đang bật

**Đã làm:** Từ nhánh 0.5.129, cho phép dùng lưới hình dựng 60 Hz đã
có trước khi lấy mẫu 30 fps khi chỉ có màn hình và tệp sự kiện,
Natural, hai công tắc con trỏ là boolean rõ ràng và ít nhất một đang bật.
Không đổi các biểu thức vị trí, làm mượt, ẩn con trỏ, vòng cú nhấp,
các mốc âm thanh, đọc tệp sự kiện hay encoder; nhánh lấy mẫu cũ vẫn
dùng với các màu đang có con trỏ, mask, webcam, mic riêng, zoom,
phụ đề, tua nhanh, HEVC, các fps khác và biên/tốc độ cắt ngoài phạm vi.

**Đã kiểm:** Dữ liệu tổng hợp 96 hình 60 Hz, mục tiêu di chuyển 18 pixel
mỗi tick và ba đoạn giữ lại. Bật thật con trỏ/cú nhấp trong NSH Web/Linux.
Draft30 con trỏ riêng, cả hai hiệu ứng, chỉ cú nhấp, và MP430 từ 25/36
mã hình lấy lệch về 0/36; 35/35 con trỏ hiển thị khớp mục tiêu với
mức làm mượt 0 (trước đó 10/35), hình ẩn con trỏ vẫn ẩn. Ba vòng cú
nhấp bắt đầu tại mục tiêu đã ghi đúng hình; hai cú nhấp trong phần bỏ
không theo sang đoạn tiếp. Draft60 72/72 giữ nguyên; PCM và PTS đầu
ra không đổi, Undo tắt hiệu ứng trở về bản trước. Vùng che đặc đối
chứng và các nhánh ngoài phạm vi không thay đổi. Kiểm thêm nguồn CFR
và PTS không đều; không suy ra nguồn CFR từ FPS trung bình.

**Tiếp theo:** Thử cảnh cuộn/kéo và con trỏ thực trên Mac được phép,
đặc biệt bật làm mượt và zoom, rồi đo nhịp/độ trễ thực tế trước khi
mở rộng phạm vi. Kết quả hiện tại chỉ xác minh dữ liệu tổng hợp và
tệp xuất, không phải độ mượt khi thu/phát native hay tăng tốc.


### 24/12 · 0.5.131 preview: bước kiểm hình trong Motion Draft 60

**Đã làm:** Khi đang mở Motion Draft 60, phím Left/Right bước 1/60
giây thay vì 1/30 giây; Shift + mũi tên vẫn một giây. Source, Draft
30 và tùy chọn fps MP4 không đổi. Dùng cùng mốc xuất phát cho chuỗi
phím; nhận ra mốc hình qua phép đổi ngược cho kết quả nguồn đúng
bằng điểm đã lưu, không dùng ngưỡng gần đúng để làm tròn vị trí.
Trên Web, khi điểm nguồn đúng bằng phép đổi ngược một tick 60 Hz,
lệnh tua có thể chọn millisecond nguyên đầu tiên bên trong hình
(tối đa 2/3 ms sau mốc) để tránh trình phát hiện hình trước. Mốc
chỉnh sửa/nguồn không đổi. Không chỉnh lệnh tua gõ tay, điểm ngoài
lưới khác biệt, Source/nháp thường, xử lý native, renderer hay mask.

**Đã kiểm:** NSH Web/Linux với nguồn 60 fps đánh mã khung, ba đoạn
rời. Từ hình 12, bản cũ hiện dãy 13,16,18,16,13,12 khi dùng
1/30 giây; ở lần đầu mốc chỉnh là hình 14 nhưng trình phát tại
.033 giây hiện hình 13. Bản mới hiện 13,14,15,14,13,12 đúng từng
bước. Qua mép cắt hiện 37,38,39,40,41,60 và đảo về 41; Shift và
mốc ngoài lưới giữ hành vi dự kiến. Kiểm thêm chuỗi 12 phím nhanh
và đảo ở hai mép. Split khi thấy hình 13 lưu nguồn
0,21666666666666667 giây (không lấy .017 của trình phát); Undo
khôi phục dự án. Bảy cặp Draft/MP4 tổng hợp giữ nguyên từng byte,
PTS, PCM, dấu âm đã giữ/bỏ và vùng che đặc. Hạn chế lấy mẫu cũ
trong đường có mask và tua Source/Draft30 không thay đổi.
Không phải phép đo độ trễ hay chứng nhận một khung hình cho mọi
trình phát native hoặc nguồn có nhịp không đều.

**Tiếp theo:** Kiểm phím và ảnh hiển thị thực bằng AVPlayer trên
Mac được phép, đo độ trễ khi tua nhanh và đồng bộ khi tiếp tục
phát. Giữ nguyên nguồn, renderer, tracker và cách ghi video.


### 24/12 · 0.5.132 preview: dừng phát khi bản nháp đang xem bị thu hồi

**Đã làm:** Nếu URL của Draft đang hiển thị thực sự mất đi, đặt
trạng thái dừng trước khi trở về Source. Giữ tọa độ nguồn đã nhận
từ trình phát; không tự phát phần video gốc. Nếu người dùng đang
chủ động xem Source, hoặc Draft cũ vẫn hợp lệ sau khi chuyển
profile thất bại, không dừng trình phát đó. Hành vi tải lại,
mở Draft mới, thông báo lỗi, điều kiện tài sản/mask và xuất file
giữ nguyên. Source vẫn chỉ là bản hướng dẫn khung hình và mask,
không phải kiểm chứng kết quả che kín khi xuất.

**Đã kiểm:** NSH Web/Linux, đoạn cắt tổng hợp và FFmpeg thật
bị chặn ở một lần dựng thử chủ động. Khi nhấn Play trên Draft
đang giữ trong bộ đệm rồi lần dựng mới lỗi, bản .131 phát Source
từ gần 0 giây dù không có lệnh Play mới. Bản .132 trở về tọa độ
nguồn gần mốc đã báo và giữ nguyên ở trạng thái dừng (không có
sự kiện Play/Playing của Source trước thao tác tiếp theo).
Đối chứng Draft đang dừng, người dùng chọn Source và phát,
Draft cũ được giữ khi đổi profile, và vùng che đặc tổng hợp.
Nút Play vẫn hoạt động sau khi trở về Source; dựng lại phải do
người dùng yêu cầu. Kiểm sáu trường hợp headless lỗi/idle và
người dùng đang phát Draft, Source hay đã dừng. Bản dựng/MP4
cùng cấu hình, các mốc video và PCM không đổi; Split/Undo
khôi phục dự án, không thay đổi tệp nguồn hay MP4 đã lưu.

**Tiếp theo:** Kiểm chuyển trình phát lúc AVPlayer đang tải/đang
phát trên máy Mac được phép, đo mốc cuối nhận được và ảnh thực.
Không khẳng định mốc dừng chính xác từng hình khi phát liên tục,
hiệu năng, bảo mật tuyệt đối của Source hoặc chất lượng thu
ScreenCaptureKit từ phép thử Web.


### 24/12 · 0.5.133 preview: giảm bộ nhớ giải mã Draft nguồn 4K có nhịp trung bình đúng 30 fps

**Đã làm:** Mở đúng một điều kiện cho giới hạn bốn luồng giải mã
video màn hình đã dùng ở .13: nguồn H.264 MP4/MOV thẳng, diện
tích ít nhất 3.840 × 2.160, không mask, Draft được phép dùng đường
giải mã tối ưu, với FPS trung bình đúng 30. Điều kiện cũ từ 50 fps
trở lên và tùy chọn tắt giới hạn giữ nguyên. Không suy ra CFR từ
FPS trung bình. 29,97; các mức khác trước 50; nguồn HD, HEVC,
xoay/mirror, mask, lượt dựng lại không tối ưu và xuất thủ công
giữ nguyên. Không đổi luồng mã hóa, webcam, âm thanh, kích cỡ
và đồng hồ hình/tiếng.

**Đã kiểm:** Hai nguồn 4K tổng hợp 30 fps, một cảnh mục tiêu di
chuyển 2,5 giây và một cảnh test pattern chi tiết 7 giây; ba
đoạn rời giữ 1,5 và 4,5 giây tương ứng. Với mỗi nguồn và mỗi
Draft30/Motion60, bốn cặp xen kẽ auto/bốn luồng trên cùng
Linux, giữ nguyên kích cỡ 960 × 540 và mọi thông số đầu ra.
Mọi MP4 cùng cấu hình trùng từng byte, mã khung giải mã, PTS
và PCM. Trung vị RAM đỉnh của riêng tiến trình FFmpeg trong
cảnh chi tiết lần lượt 499.482 → 319.980 KiB (Draft30) và
506.526 → 359.812 KiB (Motion60). Cảnh ngắn cũng giảm trong
mọi cặp; toàn bộ 16 cặp ở hai cảnh đều giảm mức RAM đỉnh.
Thời gian/CPU có biến thiên từng cặp, không kết luận nhanh hơn
trên mọi máy. Motion60 của nguồn 30 không sinh thêm hình mới.

**Kiểm Web thực:** NSH .9/Chromium qua bridge và FFmpeg với
nguồn trên và đối chứng có PTS không đều nhưng trung bình đúng
30. Năm Draft đủ điều kiện chỉ thêm -threads:v 4 ngay trước
input màn hình đầu tiên; tám đầu ra HD, mask, xuất MP4 thủ công
giữ auto. Cả 13 cặp MP4 A/B trùng từng byte, hình/PTS/PCM;
Split/Undo khôi phục dự án, nguồn, metadata sự kiện và mọi
MP4 đã lưu còn nguyên; mỗi bên 15 POST chủ động. Vùng che đặc
max RGB 0, hạn chế lấy mẫu cũ 1/90 hình Motion60 có mask
không đổi. Thêm tùy chọn benchmark 4K30 có webcam/mic/system
và tốc độ hỗn hợp, không tăng khối lượng benchmark mặc định.

**Tiếp theo:** Đo trên Mac được phép với quay cửa sổ/cuộn nhanh,
AVPlayer và ngân sách RAM tổng thể. Không coi phép đo một
tiến trình Linux là độ trễ quay/phát native hoặc RAM toàn app.


### 24/12 · 0.5.134 preview: giữ Source Go/Play khi trở về Draft30 từ Motion Draft60

**Đã làm:** Nếu đang có Motion Draft60 đã xác nhận và chủ động
yêu cầu Render Draft30, Go hợp lệ trong Source sau lúc yêu cầu
sẽ giữ đúng mốc nguồn mới nhất. Web sử dụng cùng mã nhận diện
lệnh Play đã xác nhận của .111: hai báo cáo thời gian thực sự
tiến của đúng trình phát/URL/lượt dựng. Khi kết quả đến trước,
dùng khoảng chờ có giới hạn tối đa 150 ms đã có; không thêm
timer, không tăng tần suất báo cáo. Draft30 sẵn sàng vẫn mở
thủ công được. Không có lệnh mới, Go bị từ chối, Draft30 thông
thường, hoặc chỉ bấm lane/nút tua khi đổi ngược profile vẫn
giữ hành vi cũ. Các lệnh Source của Motion60, Source button,
điều kiện giữ Draft cũ khi lỗi, mask, renderer và xuất giữ nguyên.

**Đã kiểm:** NSH Web/Linux trên dữ liệu tổng hợp có mã hình 60 Hz,
ba đoạn rời. FFmpeg thật được giữ trong lần đổi ngược profile,
trước khi dựng hoặc sau khi mã hóa xong. Hai lần Go đến
.6 và 2.2 giây trong Source: .133 mở Draft30 ở 0 (hình 12);
.134 giữ Source 2.2 (hình 132). Source Play đang tiến cũng giữ
cùng trình phát và đồng hồ, không có lệnh phát/dừng/tua/tải mới
khi bản dựng đến; thử cả trường hợp nhấn Play ngay trước khi
giải phóng bản mã hóa. Mở Draft30 thủ công tại mốc nguồn 2.2
đưa đến mốc dựng 1.4. Đối chứng Source button, Motion60 chiều
thuận, Go sai, thụ động, Draft30 thường, lane/nudge và vùng
che đặc; không mở rộng phạm vi lane/scrub/nudge chiều ngược.
Play rồi dừng trước khi đồng hồ báo tiến vẫn tự mở Draft;
đổi profile lỗi còn giữ Draft60 hợp lệ thì Source không bị
giành, URL cũ vẫn phục vụ đúng Range. Khi thành công, URL
cũ trả 404. Tổng 13 ca, 40 POST mỗi bên đều do thao tác
chủ động; 37 đầu ra MP4 và một bản đối chứng Draft cũ được
giữ trùng từng byte, PTS/PCM, dấu âm giữ/bỏ, nguồn và MP4
đã lưu; Split/Undo khôi phục dự án. Vùng che đặc max RGB 0;
lệch lấy mẫu cũ trong đường mask (2/144 ở 60, 48/72 ở 30)
không thay đổi. Thêm kiểm tra Web opt-in đổi ngược profile.

**Tiếp theo:** Đo thực tế trên Mac được phép với AVPlayer,
đổi profile khi tua/phát nhanh, và xem xét các cử chỉ Source
khác ở chiều ngược dựa trên yêu cầu/kiểm chứng riêng. Không
suy luận độ mượt native hay frame tại đúng lúc Pause từ Web.


### 25/12 · 0.5.135 preview: giảm bộ nhớ giải mã Draft 4K ở FPS trung bình chính xác 30000/1001

**Đã làm:** Bổ sung đúng một giá trị phân số 30000/1001
(khoảng 29,97 fps) vào điều kiện giới hạn bốn luồng giải mã
video màn hình của .133. Không dùng khoảng xấp xỉ hay suy
ra CFR. H.264 MP4/MOV thẳng, diện tích ít nhất 3840 × 2160,
không mask, đường Draft đã đủ điều kiện vẫn là các yêu cầu.
Giữ 30 chính xác, từ 50 trở lên và tùy chọn tắt cũ; nguồn HD,
HEVC, mask, xoay/mirror, lượt dựng lại không tối ưu, các FPS
khác và xuất tay không đổi. Không đổi luồng mã hóa, tiếng,
webcam, lấy mẫu hình hay đồng hồ.

**Đã kiểm:** Hai nguồn 4K tổng hợp có mã hình độc lập: CFR
90 hình / 3,003 giây (mục tiêu di chuyển), VFR 120
hình / 4,004 giây (nền chi tiết di chuyển)
với các khoảng PTS khác nhau dù trung bình chính xác 30000/1001.
Ba đoạn rời giữ 1,8 và 2,7 giây. Với mỗi nguồn và mỗi
Draft30/Motion60, bốn cặp auto/bốn luồng xen kẽ trên cùng
Linux, giữ kích cỡ 960 × 540 và cấu hình đầu ra. Tất cả 16
cặp giảm RAM đỉnh riêng tiến trình FFmpeg; trung vị KiB
CFR 460162 → 292894 (−36,35%) và 471820 → 303928 (−35,58%);
VFR 438332 → 264760 (−39,60%) và 473736 → 270886 (−42,82%).
32 MP4 cùng nhóm trùng từng byte; mã hình theo lưới nguồn
chiếu từ PTS, PTS đầu ra và PCM đều trùng. PCM cũng trùng
từng mẫu với bản cắt/nối nguồn 48k độc lập mã hóa AAC.
Nhịp 60 fps không thêm hình mới; không coi FPS trung bình
là số hình riêng biệt. Thời gian/CPU có biến thiên, không
khẳng định nhanh hơn; số RAM không phải toàn ứng dụng.

**Kiểm Web thực:** Tạo Draft30/Motion60 và MP4 từ hai nguồn
trên qua NSH .9/Chromium/bridge. Kiểm thêm nguồn HD, vùng
che đặc, Split/Undo và file xuất đã lưu; chỉ đường Draft
đủ điều kiện nhận tùy chọn bốn luồng ở input màn hình.
Bài kiểm thử bridge opt-in cho 30000/1001 giữ nguyên trường
hợp mặc định 60 fps.

**Tiếp theo:** Đo độ mượt và RAM tổng thể trên Mac được phép,
nhất là ScreenCaptureKit và AVPlayer khi cuộn/kéo nhanh.
Không suy diễn phép đo bộ dựng Linux thành hiệu năng native
hay thay đổi thuật toán mask.


### 25/12 · 0.5.136 preview: giữ khung webcam đầu cùng khung màn hình sau trim

**Đã làm:** Với một đoạn video giữ lại hiệu dụng (sau bước
hợp nhất các đoạn kề nhau cùng tốc độ vốn đã có) và không
mask, dùng phép so mốc PTS nguyên trên lưới nguồn 60 Hz
cho khung webcam đầu tiên, giống phần màn hình. Không
đổi điểm Out loại trừ, đồng hồ dựng, xử lý webcam đến
trễ/hết khung, đường mask, nhiều đoạn hiệu dụng, tiếng,
encoder hay thu hình.

**Đã kiểm:** Nguồn màn hình và camera tổng hợp có mã hình
riêng. Sau trim [0,45;0,95), bản .135 giữ hình màn hình
#27 nhưng webcam ở mốc 0 hiển thị #28 thay #27; camera
có mốc PTS bắt đầu 0,20 giây hiển thị #16 thay #15.
Bản sửa giữ đúng hình đầu, cả hai khung giữ ở 0,5×,
và các mốc sau theo lưới chiếu 60 Hz, không đổi PTS đầu ra.
Bài thử trực tiếp còn kiểm điểm In ngoài lưới. Web/Linux
NSH 0.9 thực qua bridge: 7 ca, 40/40 POST thành công mỗi
bản, 32 MP4 / 1.776 khung mỗi bản, 16 vị trí camera
không mask được sửa trên 12 cặp, 20 cặp MP4 giống từng
byte. Mọi mã hình màn hình, PTS hữu tỉ và PCM stereo có
dấu đã giải mã trùng trước/sau và khớp phép dựng tiếng
độc lập (1.468.800 mẫu trình bày trên mỗi kênh mỗi bản).
Kiểm Draft30/60, xuất MP4, VFR camera, camera ngắn (giữ
hình cuối), camera đến trễ và viền chưa hiện ở 9 khung
đầu/hiện ở 15 khung sau, tắt camera bằng bàn phím và Undo;
25 điểm đọc hình tạm dừng, nguồn và 16 bản xuất trước đó
giữ nguyên trên mỗi bản. Đối chứng nhiều đoạn tách rời
và mask giống từng byte: mask đen vẫn che vùng kiểm,
không sửa sai lệch khung đầu của đường masked đã có từ
.135. Tiếng thử là tín hiệu chẩn đoán, không phải nhạc
hay bản ghi người thật. Không coi việc sửa khung đầu là
chứng nhận đồng bộ native hoàn hảo.

**Tiếp theo:** Đo nguồn camera thực và AVAssetWriter trên
Mac được phép; kiểm dài phiên cùng audio đầu vào riêng.
Giữ đường mask hiện có, đưa sai lệch khung đầu masked
vào nợ kiểm Mac; không suy từ fixture Linux ra độ mượt
khi quay macOS.


### 25/12 · 0.5.137 preview: nhịp dựng 30 fps đồng bộ màn hình và webcam

**Đã làm:** Với Natural H.264 30 fps, nhiều đoạn hiệu dụng
1×, mọi biên gốc đúng lưới 30 Hz và các biên đoạn hiệu
dụng qua cổng AVTB nguyên microgiây sẵn có (biên hiệu
dụng 1/30 giây chẳng hạn không qua cổng), không
mask/zoom/caption, hai
nguồn H.264 MOV/MP4 thẳng chiều có FPS trung bình đúng 60
và mốc camera nhất quán nằm trên lưới 60 Hz, khôi phục
lưới chiếu 60 Hz của cả màn hình lẫn webcam trước lấy mẫu
30 fps. Không quét thêm packet hay giả định CFR vật lý.
Chỉ khi bật camera rõ ràng, tắt con trỏ/click/tránh click
camera, không mic rời, không seek decoder màn hình. Đường
mặt nạ, tốc độ hỗn hợp, điểm biên ngoài lưới, nguồn khác
điều kiện, xuất 60 fps, các hiệu ứng khác giữ nguyên.

**Đã kiểm trực tiếp:** Ba đoạn rời 1× tổng 1,8 giây. Với
năm cặp nguồn camera đủ điều kiện (mốc 0, đến trong khoảng
bỏ, VFR đến giữa đoạn có FPS trung bình đúng 60, camera
ngắn giữ hình cuối, camera đến sau hết đoạn), .136 có
31/54 vị trí không lấy tick chẵn; bước hình trong đoạn
đổi 1/2/3 tick (13/23/15 lần). Bản sửa đúng 54/54 tick
chẵn và 51/51 bước trong đoạn đúng 2 tick, mã hình camera
đúng theo PTS nguồn riêng kể cả VFR. 5 cặp MP4 30 fps đổi
đúng nhịp; 13 cặp khác, gồm 60 fps, VFR ngoài mức trung
bình đúng 60, hỗn hợp, mask và tắt camera, giống từng byte.
Tất cả PTS và PCM stereo đã giải mã khớp trước/sau và
phép dựng âm thanh kiểm chứng độc lập; viền camera hiện
đúng mốc, vùng đen mask đối chứng vẫn kín.

**Kiểm Web thực:** Chín dự án tổng hợp, mỗi bản 56/56 POST
thành công qua NSH 0.9/Chromium/bridge; 46 MP4, 4.380 khung
đã giải mã, 12 cặp dựng 30 fps đủ điều kiện sửa 372 vị trí
mã hình màn hình, 198 mã hình webcam thay theo đúng tick
chiếu (không ép đoạn webcam chưa hiện/hình bị giữ phải
đổi). 34 cặp MP4 còn lại giống từng byte. Tất cả PTS hữu
tỉ và PCM stereo khớp độc lập trước/sau và phép cắt/nối
tiếng tham chiếu (4.473.600 mẫu trình bày/kênh mỗi bản).
Kiểm thật Trim, Cut hai lần, đổi 2×/0,5× và Undo; 99 lượt
đọc ở trạng thái tạm dừng, 22 nguồn và 23 bản xuất đã lưu
giữ nguyên mỗi bản. Mốc hiện webcam/viền giữ nguyên,
mask đen đối chứng vẫn che kín. Cả hai nguồn thực VFR
trung bình đúng 60: 27/54 cặp mã hình ngoài tick chẵn
thành 0/54 ở cả Draft30 và MP4; VFR màn hình trung bình
3686400/61441 và 60 fps đối chứng giống từng byte (4 cặp).
11 trường hợp loại trừ thêm (mốc camera ngoài lưới, con
trỏ/click/tránh click, mic rời, Mono, zoom, caption, biên
cắt ngoài lưới, đoạn kề cùng tốc độ, HEVC): 22 cặp Draft/
MP4 giống từng byte. Tín hiệu PCM chẩn đoán không phải nhạc.

**Tiếp theo:** Đo capture/AVPlayer trên Mac được phép khi
kéo cửa sổ/cuộn nhanh; kiểm clock camera dài phiên và
theo dõi nợ mask trên Mac. Không suy từ lưới dựng thành
độ mượt native hoặc nhanh hơn/nhẹ hơn toàn ứng dụng.


### 25/12 · 0.5.138 preview: ngân sách bộ nhớ giải mã HEVC Main 4K 60 fps

**Đã làm:** Thêm một nhánh riêng vào giới hạn bốn luồng giải mã
video màn hình của Draft. Chỉ HEVC MP4/MOV thẳng, không mask,
kích thước hiển thị và coded đều đúng 3840 × 2160, FPS trung bình
chính xác 60 và cặp metadata Main/yuv420p (8-bit). Đọc thêm các
trường metadata từ lần ffprobe vốn có, không quét khung/gói tin
mới. Không coi FPS trung bình là CFR. Main 10, thiếu metadata,
xoay/lật, portrait, các độ phân giải/rate/profile khác, lượt dựng
lại ngoài điều kiện và xuất tay vẫn theo đường cũ. Nhánh H.264,
mã hóa, lấy mẫu hình, audio/webcam và tùy chọn tắt cũ giữ nguyên.

**Đã kiểm:** Hai nguồn HEVC Main 8-bit 4K tổng hợp, mỗi nguồn
180 hình mã ID riêng trong 3 giây, ba đoạn giữ rời tổng 2 giây.
CFR có 132 ảnh B giải mã thật; VFR nền chi tiết chuyển động có
PTS 1/150, 1/60, 2/75 giây, trung bình chính xác 60 (lưới chiếu
có giữ/bỏ hình). Giữ đầu ra 960 × 540, cấu hình như nhau. Với
CFR, mỗi Draft30/Motion60 đo bốn cặp thử tùy chọn input và hai
cặp trên nguyên đường dựng của bản thử: cả 12 cặp giảm RSS
đỉnh riêng FFmpeg, trung vị thay đổi theo cặp −37,17%/−37,29%;
10/12 giảm thời gian dựng, hai cặp tăng 12,4%/3,3%. Với VFR
chi tiết, bốn cặp AB/BA mỗi profile, đều giảm RSS (trung vị
thay đổi theo cặp −40,84%/−39,18%), CPU trung vị −11,22%/−17,22%,
thời gian dựng trung vị +1,77%/+0,73%. Có cặp riêng tăng
51,57%/29,45%; đối chứng cùng mã có biến thiên tới 39,14%/7,37%.
Không khẳng định nhanh hơn hay không có trường hợp chậm, không
suy luận nguyên nhân tốc độ hoặc RAM toàn app. Cả 20 cặp Main
và bốn cặp cùng mã VFR Main có MP4 trùng từng byte trong nhóm,
ID hình/PTS phân số/PCM stereo gồm padding AAC trùng tham chiếu.
Đường Motion60 khớp lưới chiếu; Draft30 giữ cửa sổ hai tick cũ,
không sửa cadence.

**Quyết định không mở Main 10:** Bản thử rộng hơn cũng giảm RAM
ở nguồn VFR Main10, nhưng hai cặp kiểm đúng đường dựng của từng
profile có độ trễ tăng; trung vị thời gian dựng Draft30
4,75→5,71 giây và Motion60 4,08→6,77 giây. Tám cặp thử trước
biến thiên khác nhau, các đối chứng cùng mã cũng có nhiễu. Vì
không đủ bằng chứng phù hợp ưu tiên nhẹ và nhanh, giữ Main 10
trên auto, không phát hành nhánh thử rộng hơn.

**Đối chứng:** Ba cặp render riêng với webcam H.264 mã ID độc
lập và mic AAC trộn 50% xác nhận cùng byte, 300 khung màn hình
và webcam mỗi bên, PTS/PCM trùng tham chiếu; chỉ input video
màn hình nhận tùy chọn giới hạn trên hai Draft, MP4 HEVC xuất
tay không nhận. Nguồn và dự án không đổi.

**Kiểm Web thực:** 6 dự án trên NSH .9/Chromium/bridge: Main
CFR, Main VFR nền chi tiết, Main10 VFR, HEVC 60000/1001, HEVC HD
và mask che đặc. 27 POST mỗi bên đều chủ động; 25 cặp MP4
trùng từng byte, 2280 slot hình và PTS, PCM stereo hết padding;
44 vị trí Go đọc đúng hình Draft mỗi bên. Chỉ 5 Draft Main đủ
điều kiện nhận giới hạn; 20 đầu ra còn lại không nhận, kể cả
hai Draft Main10 (trùng với bản ổn định và bản thử rộng hơn).
360 slot vùng che đặc RGB0 mỗi bên. Split/Undo khôi phục toàn
dự án và Draft; 6 nguồn, 12 bản xuất đã lưu mỗi bên giữ nguyên.
Xuất H.264/HEVC thật trong Web. Chromium Linux không xác minh
được hình Source HEVC (videoWidth/videoHeight=0 dù báo sẵn sàng);
ảnh giao diện là hình H.264 giải mã của Draft, không phải native.

**Tiếp theo:** Xác minh trên Mac được phép với HEVC thực,
AVPlayer, quay cuộn/kéo cửa sổ nhanh và ngân sách RAM toàn app;
xem xét Main 10 riêng nếu có đo độ trễ đủ thuyết phục. Không
nới điều kiện decode hoặc thay cadence/mask khi chưa có đối chứng.


### 25/12 · 0.5.139 preview: phân biệt metadata Source với hình ảnh đang hiển thị trên Web

**Vấn đề:** Trên NSH Web .9/Chromium Linux, Source HEVC tổng hợp có
âm thanh, `readyState=4`, đồng hồ chạy khi người dùng bấm Play, nhưng cả
hai kích thước video bằng 0, không có khung hình giải mã được quan sát
và không có lỗi media. Giao diện cũ chỉ ghi Source/frame guide; Draft
H.264 vẫn mở được và có dấu nhận dạng hình thực. Điều này không chứng
minh tất cả trình duyệt không hỗ trợ HEVC hoặc lỗi trên AVPlayer.

**Đã làm:** Chỉ lúc Source Web đã nhận metadata mà thiếu kích thước dương,
thêm dòng thông tin dưới vùng hình: kích thước chưa được báo lúc tải;
nếu hình trống, dùng Render preview hoặc chọn Draft đã có. Dòng này
không che vùng hình/mask, không tự render, chuyển nguồn, sửa thời gian
hay đổi bộ giải mã. NSH .9 không cung cấp sự kiện resize/presentation
cho Video TSX; vì vậy nội dung nói về thời điểm tải, không khẳng định
tình trạng hình hiện tại. Ẩn khi đổi media, lỗi, reload, mất kết nối
hoặc khi có metadata kích thước dương. Lỗi thật và Reload video vẫn
hiển thị như trước; mất tracking Sensitive vẫn che kín.

**Nghiệm thu:** Kiểm opt-in `tests/check-web-source-picture.py` chạy UI
thực đóng gói NSH .9, Chromium sandbox, HTTP có xác thực và bridge,
HEVC thiếu hình, H.264 giữ lại phản hồi thật trước metadata, HTTP404
và Reload khi tệp quay lại, Source→Draft→Source, phản hồi Source cũ
được giải phóng sau khi chọn Draft, và Sensitive mất tracking. Kiểm
thêm ở 1024×660 để dòng không bị cắt hoặc đè hình. So sánh MP4/Draft
trước-sau trên cùng dữ liệu tổng hợp cắt giữ nhiều đoạn, giải mã dấu
hình, PTS phân số và PCM stereo, che kín và tệp gốc/xuất cũ. Đây là kiểm
chức năng chọn nguồn và hướng dẫn UI, không phải đo FPS/compositor.

**Tiếp theo:** Kiểm playback và quay thật trên Mac cloud được phép,
đặc biệt HEVC, cuộn/kéo cửa sổ nhanh và đồng bộ AVPlayer. Giữ nguyên
chính sách bộ nhớ Main8 của .138 (Main10 vẫn auto); không đổi mask
tracking. Khi NSH cung cấp sự kiện kích thước/hình sau metadata, đánh
giá lại hướng dẫn dựa trên sự kiện ấy thay vì đoán bằng bộ đếm giờ.


### 25/12 · 0.5.140 preview: thông báo lỗi bộ mã hóa không lẫn tệp dựng tạm

**Vấn đề:** Trên NSH .9 Web/Linux với Draft đã dựng và MP4 trước đó
đã lưu, một lần xuất MP4 60 fps tiếp theo nhận mã lỗi thật từ FFmpeg
(không có encoder thử nghiệm). Giao diện .139 báo đúng Export failed,
giữ Draft, nhưng chèn tên tệp tuyệt đối trong thư mục `.stillframe-*`
vào thông báo/Details. Tệp tạm này bị dọn sau lỗi, không phải đích xuất
của người dùng và không giúp xử lý lỗi encoder.

**Đã làm:** Sau đúng các phân loại lỗi hiện có, chỉ thay chuỗi chính
xác tên tệp xuất tạm do renderer tạo bằng `[temporary output]` trong
thông báo FFmpeg. Giữ nguyên nguyên nhân, chẩn đoán nguồn khác, lỗi
dung lượng/quyền ghi, tiền tố Preview/Export, cơ chế retry/cancel,
đích xuất, lựa chọn Draft và mask. Không phải che mọi đường dẫn hoặc
đổi bộ mã hóa.

**Nghiệm thu:** Bài kiểm thử lỗi MP4/GIF/Draft với chuỗi chẩn đoán
riêng và lỗi encoder thực; đích cũ còn nguyên, Draft giữ đúng số lần
fallback đã có, không tự retry MP4. Web/bridge thực dùng nguồn chuyển
động tổng hợp và Sensitive mất tracking, giữ Draft30 đang phát/xem
qua điểm cắt khi job MP4 60 fps đang chờ; lỗi thật, thử lại bằng một
Click mới, cùng thông số và receipt mới. So sánh độc lập IDs, PTS
phân số, PCM stereo và tệp export trước-sau; mask che kín vẫn đen
hoàn toàn. Không đo hiệu năng hay FPS compositor.

**Tiếp theo:** Kiểm lỗi thiết bị/bộ mã hóa và chuyển động thật trên
Mac cloud được phép, giữ thông tin chẩn đoán hữu ích và ngăn nhầm
receipt; không đổi AVPlayer/ScreenCaptureKit hoặc tối ưu tracking
mask khi chưa có bằng chứng native.


### 25/12 · 0.5.141 preview: chọn đúng cảnh khi Prev/Next cut trong Motion Draft 60

**Vấn đề:** Với Draft60 đã dựng trên Web/Linux, biên giữ lại đúng
khung 65/60 giây (nguồn 2,4 giây) bị trình phát biểu diễn thành
1,083 giây. Prev cut và Next cut đã chọn đúng tọa độ nguồn nhưng
ảnh dừng là hình 64, dấu nguồn 105 ở cảnh trước, thay vì hình 65,
dấu 144. Biên 31/60 giây là đối chứng trình phát làm tròn lên.

**Đã làm:** Chỉ với nút Prev cut/Next cut trong Motion Draft60
đã xác nhận trên Web, dùng cùng quy tắc trình bày của bước phím
0.5.131: khi điểm nguồn chính xác bằng phép đổi ngược của tick
60 Hz, yêu cầu millisecond nguyên đầu tiên nằm trong hình. Tại
65/60, đích hiển thị là 1,084 giây, tọa độ nguồn vẫn 2,4 giây.
Nếu đoạn giữ lại cuối quá ngắn và renderer làm tròn mất tick đó,
không có hình mới để hiển thị; Web đã thử nghiệm giữ hình cuối
giải mã được, tọa độ cắt logic vẫn chính xác. Không thêm dung sai
làm tròn hoặc tua lần hai. Giữ nguyên mốc
ngoài lưới, gõ Go, scrub, nút ±1 s, Source, Draft30, xử lý native,
renderer, lịch sử, mask và tệp xuất.

**Nghiệm thu:** Kiểm lệnh Seek headless theo từng thao tác cho
Motion60 Web, biên lên/xuống, điểm ngoài lưới, Go, Source, Draft30
và fixture host macOS (không phải AVPlayer thật). NSH Web đóng gói
thực tế dùng nguồn 60 fps đánh dấu hình/PTS, tempo hỗn hợp, biên
ngoài lưới và mask mất tracking che kín. Kiểm Prev/Next bằng click
và Enter, nhấn kế tiếp, Mark In/Trim chính xác mốc nguồn và Undo.
Đối chứng đoạn cuối 1/240 giây cho 65 hình đã dựng: không
có hình 65, trình phát giữ hình 64 (dấu 105), Mark In/Trim lưu
đúng nguồn 2,4 giây và Undo khôi phục. Đối chiếu khung hình giải
mã và PTS hữu tỉ, PCM stereo với nguồn độc lập; tệp xuất và
nguồn giữ nguyên. Đây không phải bằng chứng
độ trễ tua, tốc độ thu hình hay thông số native.

**Tiếp theo:** Kiểm hiển thị tại biên và tua nhanh bằng AVPlayer
trên máy Mac cloud được phép; đo chuyển động cuộn/kéo thực tế.
Không suy ra hành vi native từ trình duyệt.


### 25/12 · 0.5.142 preview: giữ phát khi lặp chỉnh Zoom không đổi

**Vấn đề:** Trong Draft30 Web/Linux đang phát, chọn “Use current
range” khi khoảng thời gian đã trùng hoàn toàn Zoom được chọn vẫn
đổi về Source đang dừng và gửi một POST project thừa. Bridge đã
nhận ra nội dung trùng và bảo toàn file/receipt Draft; không phải
lỗi mất dữ liệu hay bộ dựng. Việc ngắt phát và làm lại công việc
UI là không cần thiết.

**Đã làm:** Chỉ trong updateZoom, so sánh chính xác các trường được
yêu cầu với Zoom hiện tại trước commit/mode(false). Không có dung
sai gần đúng; bất kỳ trường nào thực sự khác vẫn lưu theo đường cũ,
kể cả chỉnh tâm, scale, range. Không đổi renderer, lịch sử, mask,
capture hay cách bridge xác minh tệp.

**Nghiệm thu:** NSH Web đóng gói thật với Draft30 và Motion60:
click/phím Enter dùng lại range đã trùng giữ player đang phát,
không thêm POST hay Undo. Đặt lại đúng tọa độ tâm thực sự đã lưu
trong Source cũng không ngắt phát; tọa độ bấm vẫn qua bước làm
tròn bốn chữ số thập phân có sẵn, không thêm dung sai so sánh.
Hai fixture rộng (thường và Sensitive mất tracking) mỗi bên A/B
kiểm 7 MP4/case, tổng 2.310 hình với PTS hữu tỉ, PCM stereo khớp
nguồn tham chiếu độc lập và 1.155 hình mask đen RGB 0; tất cả tệp
trước/sau cùng mô hình khớp byte. POST chủ động 14→11 mỗi case
(do bỏ 3 yêu cầu trùng), đổi tâm/range thật và hai Undo lưu đúng.
Ba test headless Web/Linux đỏ ở bản cũ, xanh ở bản mới. Không
phải bằng chứng AVPlayer/capture native, FPS hay độ trễ.

**Tiếp theo:** Kiểm thao tác Zoom và phát native trên Mac cloud
được phép khi có, đo luồng capture/window-drag thực tế. Giữ nợ
tracking mask native riêng; không có thêm giả định FPS hay tốc độ.

 
### 25/12 · 0.5.143 preview: nhịp 2× đều trong đoạn dựng hỗn hợp 60 fps

**Vấn đề:** Nguồn tổng hợp 60 fps lưu đúng 240 hình có mã ID và
PTS. Đoạn giữ [1,25;2,25) ở 2× trong bản dựng 1×/2×/0,5× có
30 hình ở đầu ra 60 fps, nhưng bản .142 lấy ID 76,77,80,82…
thay vì 75,77,79,81…; 9 bước 1 tick, 11 bước 2 tick, 9 bước
3 tick. AVTB microsecond làm sai việc làm tròn mốc nửa tick
trước bộ lọc fps cuối, dù PTS đầu ra vẫn đều.

**Đã làm:** Chỉ nhánh Natural H.264 60 fps màn hình, gồm Motion
Draft 60 và MP4 tay đủ điều kiện, khôi phục time base 1/120 sau
khi đã chiếu timestamp nguồn qua fps=60 và quyết định cắt/tốc độ.
Yêu cầu ít nhất một đoạn 2×, tốc độ thuộc tập 0,5×/1×/2× (không
bắt buộc đủ cả ba; kể cả các đoạn rời đều 2×), nhiều đoạn giữ
hiệu lực sau gộp,
biên nguồn đúng cả hai lưới 60 Hz và microsecond, offset và độ
dài mỗi đoạn đầu ra nguyên tick 60 Hz theo Fraction chính xác.
Nguồn MOV/MP4 H.264 thẳng, mốc 0, average đúng 60 là ràng buộc
metadata, không khẳng định CFR. Không quét thêm packet. VFR
vẫn đi qua phép chiếu timestamp thực có sẵn; không tạo hình
thật ở chỗ nguồn giữ/mất. Chỉ cho tệp event sẵn có khi tắt rõ
cả con trỏ và click; không mở sang camera, mic riêng, mask,
zoom, caption, hiệu ứng khác, biên lệch, fps/codec khác hoặc
seek dựa vào đầu vào. Audio và PTS đầu ra giữ nguyên.

**Nghiệm thu:** Kiểm A/B trực tiếp 22 nhóm dữ liệu tổng hợp:
sáu nhóm đủ điều kiện, trong đó năm nhóm (CFR/VFR average
đúng 60, Draft/MP4, event không hoạt động và Split liền kề
cùng tốc độ) mỗi nhóm sửa 21 vị trí 2×, khớp 210/210 ID chiếu.
Split 2× liền kề giữ đúng byte và PCM so với bản chưa Split.
Hai đoạn rời đều 2× sau trim sửa thêm 37 vị trí, khớp 48/48
ID chiếu. Cả 29 bước CFR 2× trong ca hỗn hợp đều tăng 2 tick.
Nguồn VFR thực có khoảng 1/120, 1/40, 1/60 giây, 240 ID
giải mã nhưng lưới chiếu chỉ 121 ID khác nhau, đối chứng
độc lập từ PTS thật. 16 đường loại trừ giống byte, gồm VFR
average lệch, fps30, Mono, active event, mask, zoom/caption,
tốc độ khác, biên nguồn/đầu ra lệch, không 2×, một đoạn,
webcam, mic và HEVC. PCM stereo khớp nguồn tham chiếu độc
lập ở nhóm đủ điều kiện; hai test mới đỏ ở .142, xanh ở
bản mới. Kiểm UI thực đóng gói NSH .9: chọn chính xác đoạn Source,
đổi thành 2×, Draft30/Motion60, MP4 60 và Undo. Trên Web
compact VFR, 21 vị trí lệch của cả Motion60 và MP4 đã về
oracle, các tệp không đủ điều kiện/Undo giữ byte. Kiểm ảnh
đứng tại các mốc đầu ra nguyên millisecond, phát qua mép
2×/0,5× bằng cùng player, PTS, PCM, mask che kín, nguồn và
receipt cũ; callback hình khi đang phát là phép quan sát
có giới hạn, không phải bộ đếm hình rơi.

**Tiếp theo:** Xác minh FPS thực đã ghi và xem trên Mac cloud
được phép; không nới điều kiện sang FPS/tốc độ khác khi chưa
có oracle riêng. Không đo hay hứa tốc độ mã hóa, capture/window
drag, AVPlayer, hoặc tối ưu tracker mask từ kiểm Linux này.


### 25/12 · 0.5.144 preview: giữ tín hiệu tiếng ở lát dựng chậm cực ngắn

**Đã làm:** Khi người dùng đổi đúng 0,5× một đoạn tiếng rất ngắn,
FFmpeg 7.1.6 có thể kết thúc bộ lọc atempo mà không trả mẫu nào dù
phần nguồn giữ lại có tín hiệu. Chỉ với đoạn tiếng hiệu dụng có tối đa
800 mẫu nguồn theo phép làm tròn đồng hồ đã quy về 48 kHz và tối đa
1.600 mẫu đầu ra, thêm 3.200 mẫu số 0 sau atrim đã có rồi mới chạy
atempo. Giới hạn riêng tối đa tám đoạn đủ điều kiện mỗi track; nếu nhiều
hơn giữ đường cũ. Ngữ cảnh bổ sung chỉ là số 0, không lấy thêm mẫu từ đoạn bỏ. Không đổi
số mẫu đích, ghép, chỉnh âm lượng, chuỗi hiệu ứng audio, hình/webcam/PTS
hoặc mask; việc giải mã/đổi tần số lấy mẫu và AAC/limiter/chuẩn hóa vẫn
có hành vi cũ, có thể có đuôi codec quanh biên hoặc thay đổi toàn mix.
Đoạn 0,5× dài hơn hoặc tốc độ khác giữ đường trước, cả điều kiện 4× của .128.

**Đã kiểm:** Trên NSH 0.9 Web/Linux thực, chọn Source 1,400–1,416 giây
và đổi 0,5× một lát có dấu tiếng chẩn đoán. .143 cho cả lát đầu ra
1.536 mẫu/kênh bằng 0 trong Draft 30/60 và MP4, dù ở 1× nguồn
giữ lại có dấu tiếng. Bài hồi quy dùng phép cắt mảng mẫu nguồn riêng
và nối đúng 3.200 mẫu 0 để đối chiếu FFmpeg thực trước AAC: khớp
từng mẫu PCM16 trước AAC trong bài đơn vị; mẫu bên ngoài đoạn đổi tốc độ
trong phép so PCM thô, cực tính và kênh đối chứng được giữ. 19 cặp dựng trực tiếp có 1.109 khung mỗi bản,
mã hình/PTS giữ nguyên; 8 cặp chỉ thay tiếng ở đường đủ điều kiện,
11 cặp giống từng byte gồm im lặng, 801 mẫu, đoạn dài, tốc độ khác,
hai đoạn chạm nhau, chín đoạn và đối chứng lọc/chuẩn hóa có đoạn 0,5×
dài hơn ngưỡng. Đoạn ngắn đủ điều kiện vẫn chạy chuỗi lọc/chuẩn hóa
đã có nếu người dùng bật. Lát
16 ms hệ thống và mic lossless riêng có RMS khoảng 9.851–9.871 theo
PCM16 thay vì 0; thử thêm mic AAC và nguồn 44,1 kHz, webcam và
đối chứng che kín. Thêm năm cặp direct: mic ALAC vào trong lát giữ
(1,404 s) khôi phục tín hiệu, mic vào sau lát (1,420 s) vẫn im lặng
và file giống từng byte; ba ca đoạn ngắn bật lọc mic, chuẩn hóa hoặc
cả hai khớp toàn bộ PCM đã giải mã với tham chiếu độc lập từ dữ liệu
nguồn đã cắt và chuỗi lọc cũ (không đòi toàn mix ngoài lát giữ bằng
trước/sau khi bật xử lý động). 5 ca Web thực ở 1280×780 mỗi ca 9 POST
và 7 MP4; cả 1.530 khung/PTS và màn hình/camera giữ nguyên, 12 MP4
có lát tín hiệu phục hồi, im lặng và Undo giữ nguyên. Không coi RMS
là đánh giá nghe hay chứng nhận chất lượng/đồng bộ thu thật.

**Tiếp theo:** Xác minh tiếng nói/cú nhấp thực và thiết bị ghi trên
Mac được phép trước khi cân nhắc mở rộng ngưỡng hoặc điều chỉnh
cách đổi tốc độ; giữ nguyên điều kiện khác và nợ mask/capture native.


### 26/12 · 0.5.145 preview: đúng nhịp mép vòng lặp GIF 15 fps

**Đã làm:** Định dạng GIF chỉ biểu diễn mốc theo đơn vị 10 ms.
Nút xuất GIF luôn chọn 15 fps; trước đây bộ dựng giữ khung cuối
7 đơn vị dù lưới thời gian của cả N khung cần lần lượt 7 hoặc 6.
Dùng đúng hiệu hai mốc làm tròn N×100/15 và (N−1)×100/15 để
có thời điểm kết vòng gần nhất với N/15 giây của số khung thực sự
dựng, không phải hiệu chỉnh thời lượng nguồn đã cắt. Khung cuối
giữ 6 hoặc 7 đơn vị, không bằng 0. Không đổi lấy mẫu hình, mốc
các khung trước, palette, trong suốt, vòng lặp, MP4/Draft, tiếng,
mask hay các FPS GIF khác được gọi riêng qua CLI.

**Đã kiểm:** Bản .144 NSH Web/Linux thực dùng Source Trim hoặc
2× chọn đoạn có 2/5/8 khung GIF: vòng dài 14/34/54 centigiây
thay vì 13/33/53; đối chứng 3 khung đúng 20. Tín hiệu stereo
và mã hình nguồn/webcam độc lập, vị trí bị che kín, các bản đã
xuất và Undo giữ nguyên. Đối chiếu 20 cặp GIF dựng trực tiếp
(151 khung mỗi bên) trên cùng nguồn cho thấy 9 cặp đủ điều kiện
chỉ thay đúng một byte thời gian trong Graphic Control Extension
của khung cuối (7→6); toàn bộ RGBA giải mã, mốc và khoảng
giữ trước, bảng màu, vòng lặp vô hạn và các khối khác giữ nguyên;
131 GCE của khung cập nhật mang cờ trong suốt, không có nghĩa
131 ảnh RGBA đã ghép phải trong suốt. 11 cặp còn lại trùng từng
byte, gồm 1/3/4/6/7/30 khung, FPS CLI 10/24/25/30/60.
Có nguồn nhịp không đều (144 mã hình khác nhau, khoảng mốc 1/60
và 1/30), hình lặp tĩnh, đoạn tách/đổi tốc, webcam và đối chứng
che đen toàn màn hình. Bốn ca Web thật ở 1280×780 đối chiếu 12
cặp GIF (78 khung mỗi bên) và 8 cặp Draft60/MP4 (108 khung mỗi
bên): 5 GIF chỉ thay một byte cuối; các cặp còn lại giống từng byte,
mã hình/mốc và PCM stereo đo độc lập khớp, 7 POST mỗi ca mỗi
bên, giữ nguồn và bản đã lưu, Undo chính xác.

**Tiếp theo:** Kiểm tra phát GIF dài và nguồn quay thật trên
thiết bị macOS được phép; khác biệt mỗi vòng là 10 ms ở ca
đo, không suy ra độ mượt hiển thị, độ trễ hoặc tốc độ bộ mã hóa.
Giữ nợ capture và mask native.

### 26/12 · 0.5.146 preview: con trỏ theo đúng cửa sổ zoom ở khung cắt

**Đã làm:** Bộ dựng video đã lượng tử hóa mép cửa sổ zoom theo
chỉ số khung output; con trỏ và vòng nhấp lại tìm mép bằng thời
gian float. Ca bốn đoạn 1×/2×/0,5×/1× có offset tích lũy
2,8000000000000003 s: zoompan đổi tâm ở khung 2,8 s nhưng
con trỏ/vòng mới vẫn chiếu qua tâm cũ. Dùng chung chỉ số khung
đã dùng cho zoompan khi chiếu pointer/halo theo từng khung. Không
đổi công thức, ngưỡng lượng tử, đường easing, interpolation/smoothing,
chọn sự kiện, nhịp hình/tiếng, vị trí camera avoidance tính theo
thời gian nhấp liên tục hay luật che.

**Đã kiểm:** Với nguồn tổng hợp dấu xanh cố định và click tím,
trình FFmpeg thật ở 15/30/60 fps: tâm click lệch ~149 px trên
khung 320 px ở .145, trong bản sửa nằm sát dấu nguồn (sai số
cho phép 10 px trong oracle ảnh nén). Kiểm ngay trước/sau mép,
24 fps không có tick đúng 2,8 s, và zoom ngắn nằm giữa hai tick.
Đối chiếu trực tiếp cùng đường đồ họa, mốc khung và âm thanh,
và luồng Web thực với Draft, MP4/GIF và Undo.

**Tiếp theo:** Thử chuỗi zoom/con trỏ khi cuộn và kéo cửa sổ
trên nguồn quay thật bằng máy macOS được phép; đây chỉ là hiệu
chỉnh nhánh tọa độ overlay offline, không đo cadence ghi/phát
native hay độ trễ cảm nhận. Giữ nợ mask/capture native.

### 26/12 · 0.5.147 preview: giữ hiệu ứng con trỏ qua Split không đổi nội dung

**Đã làm:** Nút Split chỉ tách đoạn thành hai đoạn chung điểm nguồn,
giữ đúng tốc độ và không bỏ hình/tiếng. Bộ dựng hình/tiếng trước đây
đã có đường xử lý liên tục cho các đoạn chạm nhau cùng tốc độ; ở
0.5.23, tối ưu hình cố ý không thay đường con trỏ. .146 vẫn cắt
ngắn cửa sổ nội suy, smoothing và vòng click theo từng đoạn. Nguồn
mẫu tại 1,6 s: vòng click đang hiện biến mất ở hình 96 khi Split,
con trỏ nhảy qua vị trí trung gian. Chỉ ở dự án không có mask, dùng
cùng cửa sổ **sự kiện pointer** cho các đoạn có endpoint nguồn bằng
nhau tuyệt đối và tốc độ bằng nhau tuyệt đối. Vẫn giữ đối tượng cut,
lựa chọn cut ở mỗi frame, phép đổi giờ nguồn, zoom, camera avoidance,
lifetime click 0,38 s, quy tắc hide/mẫu thưa, và mọi đường video/audio.
Chỗ bỏ dù 1 ns, chỗ đổi tốc độ và dự án có mask không có cửa sổ
sự kiện mới đi qua mép. Cơ chế tra sự kiện cũ (kể cả epsilon và giữ
vị trí con trỏ trước đó) không đổi; không suy ra rằng con trỏ cũ
luôn không chứa trạng thái từ đoạn đã bỏ. Không gộp hoặc viết lại
danh sách đoạn.

**Đã kiểm:** Cùng nguồn hình và tín hiệu stereo tổng hợp, ở ca 1×
khung 1,6 s vẫn có vòng click và vị trí con trỏ nối tiếp như bản
chưa chia ở 15/30/60 fps. FFmpeg và luồng editor Web kiểm Split
thực, dựng Draft cùng bản xuất, Undo, mốc hình/tiếng và bản xuất cũ.
Kiểm các ranh giới thật (kể cả khoảng bỏ 1 ns), hide, nhiều đoạn
chạm, tốc độ khác, mask và camera avoidance. Không đảm bảo mọi
tệp hoặc mọi mô hình số thực sau Split đều giống từng byte; sửa
cửa sổ hiệu ứng, không đổi đồng hồ hay phép lượng tử.

**Tiếp theo:** Thử đường con trỏ từ các cú cuộn/kéo cửa sổ thật
trên máy macOS được phép, gồm đoạn chia ngay giữa cú nhấp và
mốc đổi tốc độ. Không coi kiểm tra offline là phép đo FPS, tốc
độ quay/phát native hoặc RAM/tốc độ toàn ứng dụng.

### 26/12 · 0.5.148 preview: giảm CPU dựng atlas vòng click tĩnh

**Đã làm:** Khi dựng vòng click, cùng một khoảng cách tâm của
điểm ảnh được dùng cho 11 tile tuổi và các điểm đối xứng. Tính
đúng một góc phần tư bằng công thức hypot và nửa điểm ảnh cũ,
tính trước bán kính/độ mờ từng tuổi, dùng RGBA nguyên vẹn khi
đối xứng từng tile rồi từng dòng. Không đổi alpha, màu, kích cỡ,
PAM header, lifetime, vị trí click, zoom, cửa sổ sự kiện, timeline,
mask, camera, âm thanh hoặc tham số encoder; không cache toàn cục
và không thêm thư viện. Cỡ lẻ giữ đúng tâm, cỡ rỗng giữ kết quả cũ.

**Đã kiểm:** So byte toàn bộ PAM 125 cỡ (117 cỡ chẵn 24–256 px
có thể dùng trong ứng dụng và 8 ca lẻ/rỗng). Hai lượt đo Linux riêng
với 6 + 8 cặp A/B đổi thứ tự AB/BA ở mỗi cỡ 24/78/156/256,
cùng màu/dữ liệu, kèm đối chứng A/A, tất cả 56 cặp CPU thấp hơn.
Lượt lặp: trung vị thời gian CPU riêng phần tạo PAM lần lượt
4,35→0,84; 51,85→8,43; 170,14→25,53; 468,52→69,66 ms.
Trung vị tỷ số ghép cặp B/A lần lượt 0,185/0,162/0,150/0,150;
toàn bộ tỷ số CPU lượt lặp 0,128–0,311, A/A 0,855–1,359;
wall time B/A 0,129–0,310. Không suy diễn độ trễ toàn pipeline.
Peak cấp phát Python đo riêng bằng tracemalloc ở cỡ nhỏ tăng
58.613→69.385 B (+10.772 B), ba cỡ còn lại giảm; không phải RSS.

Nguồn hình/camera đánh số, tín hiệu stereo tổng hợp: 7 cặp dựng
trực tiếp 456 khung mỗi phía (min/cap, màu, nhiều tốc độ, không
click/không event, mask mất dấu với camera, GIF). Web NSH thật
1280×780 và 1024×660: bật click, Draft/MP4, tắt, Undo; thêm control
mask, 14 cặp tệp 1.260 khung/phía gồm ca viewport lặp và đúng 18
POST chủ động/phía. Mỗi cặp tệp mã hóa giống từng byte, giải mã
độc lập ID hình/camera, PTS, stereo PCM và GIF clock; ROI nguồn
màn hình vẫn đen ở control mất dấu, vòng click/camera có thể
hiện theo chính sách cũ (không hứa toàn bộ hình đều đen).
Hủy thật trong lúc encoder chạy tiến độ, exit 130 và bản xuất cũ
giữ nguyên, dọn staging; không phải đo nút hủy đang tạo atlas.
Kiểm thử ca đối xứng/cỡ lẻ và đếm số lần hypot riêng.

**Tiếp theo:** Đo toàn bộ thời gian dựng, RSS và độ mượt playback
trên môi trường native macOS được phép nếu có; tối ưu phần atlas
không chứng minh cải tiến tốc độ ghi/cắt/phát hay RAM toàn ứng
dụng. Nợ capture/mask khi cuộn/kéo cửa sổ giữ nguyên.

### 26/12 · 0.5.149 preview: giảm CPU dựng ảnh con trỏ tĩnh

**Đã làm:** Tách việc tính bảy cạnh cố định của polygon con trỏ
và thông số giao cắt từng scanline khỏi vòng lặp từng điểm ảnh.
Dùng đúng phép so sánh ngang nghiêm ngặt (điểm đúng giao điểm
không được tính ở bên trái), tái sử dụng hiệu và tích từng dòng,
giữ phép chiếu, hypot, clamp, khoảng cách có dấu, tính viền,
lõi, alpha và làm tròn cũ. Không làm tròn mới, không xấp xỉ,
không cache toàn cục hoặc thư viện mới. Không đổi nhịp lấy
vị trí con trỏ/halo, smoothing, hide, camera, mask, audio
hay encoder. Cỡ lẻ/rỗng helper giữ kết quả.

**Đã kiểm:** So từng byte P7 RGBA ở 123 cỡ chẵn 12–256 px
được renderer dùng và 15 ca lẻ/rỗng (138/138), gồm viền/lõi,
alpha 0, 255 và trung gian; thêm hai kiểm thử scalar độc lập.
Hai lượt đo cùng tiến trình, thay thứ tự AB/BA với A/A: 20/20
và 39/40 cặp CPU riêng phần sinh ảnh giảm. Lượt lặp ở cỡ
12/40/78/156/256, trung vị tỉ số ghép B/A
0,556/0,510/0,353/0,459/0,482 (khoảng giảm 44–65%); cỡ 256
trung vị thời gian CPU 559,10→279,09 ms. Ca nhỏ 12 có một
ngoại lệ 4,246 B/A, đối chứng A/A cỡ này dao động 0,262–5,292;
giữ đầy đủ số đo. Đo thêm mỗi batch 64 ảnh cỡ12 hoặc16 ảnh
cỡ40 tạo độc lập, so byte trong phép đo, 8/8 cặp mỗi cỡ thấp
hơn, trung vị B/A 0,497/0,447. Không suy diễn độ trễ toàn
pipeline. Đỉnh cấp phát Python đo riêng tăng 2.112–9.960 B
trong 5 cỡ, không lưu sau lần tạo; đỉnh RSS tiến trình Python
mới (gồm interpreter và một ảnh) bằng nhau ở sáu cặp mỗi cỡ
12 (12.544 KiB) và256 (13.056 KiB), không phải RAM toàn ứng dụng.

Bảy cặp dựng trực tiếp 432 khung/phía (min12, cap256/4K,
không cursor, cursor+halo, chỉ halo, MP4/GIF); Web NSH thật
1280×780 và1024×660, chỉnh Cursor size 2→2,25, dựng Motion
Draft60/H.264, Undo; 12 cặp tệp 1.080 khung/phía (gồm viewport
lặp), đúng 8 POST chủ động/phía cho mỗi viewport. So byte
tệp mã hóa, ID màn hình ở đoạn thấy được, camera, PTS, PCM
stereo độc lập, GIF clock. Kiểm vị trí cursor di động trên
nguồn màn hình đã che (360 slot cursor hiện đúng vùng và 72 slot
hide không hiện mỗi phía Web), 576 vùng marker màn hình mất
dấu có RGB0, ROI rộng nhất đo max1 do codec (không hứa cả hình
đen). Camera vẫn hiện riêng theo chính sách cũ. Không suy ra
FPS/phát mượt.

**Tiếp theo:** Nếu có máy macOS được phép, đo riêng thời gian
cả pipeline và capture khi cuộn/kéo cửa sổ thực; tối ưu raster
offline không chứng minh tăng tốc quay, dựng, phát hay RAM toàn
ứng dụng. Không thay nợ tracking mask.


### 26/12 · 0.5.150 preview: nút ±1 giây cùng nhịp khung với bàn phím Motion60

**Vấn đề:** Trong Motion Draft60 đã xác nhận trên Web/Linux,
đang dừng tại tick 5/60, +1 s gửi 1,083 giây cho trình phát,
dừng ở hình 64 (dấu hình màn hình/camera 109) thay vì tick 65/60
(dấu 110 ở đoạn giữ lại sau cắt). Shift+Right đã dừng đúng
hình 65 tại 1,084 giây. Theo chiều ngược, nút −1 s dừng ở hình
4, bàn phím dừng hình 5. Thêm một +1 s vượt đoạn mất tracking
hiện camera 199 thay vì 200, màn hình nguồn vẫn bị che kín.

**Đã làm:** Chỉ với nút ±1 s đang ở Motion Draft60 đã xác nhận
trên Web, điểm nguồn bằng chính xác phép đổi ngược của tick
60 Hz thuộc [0, thời lượng), gồm đầu nhưng không gồm EOF, dùng bộ bước nguyên tick sẵn có
của Shift+Arrow, yêu cầu ms đầu tiên trong hình như 0.5.131.
Không thêm dung sai. Xóa chuỗi phím trước và sau mỗi nút để
bắt đầu từ playhead logic thực tại, không nối một chuỗi cũ.
Tọa độ nguồn chính xác theo nhịp này, kể cả ULP ở phép cộng/
trừ; điểm ngoài lưới và điểm kết thúc không đi vào nhánh mới.
Tua chạm biên vẫn chặn theo thời lượng; Source, Draft30,
Go, scrub, native, renderer, capture, lịch sử, mask và tiếng
không đổi. Không có lời hứa khung mới tại EOF.

**Nghiệm thu:** Trên bộ thử headless NSH .9, 2 trên 26 lệnh
Seek sai chính xác ở hai nút Web trước sửa, 26/26 đúng sau;
ca native chỉ là lệnh dispatch fixture. Thực tế Web 1280×780
và 1024×660, nguồn/camera 300 hình đánh số 60 Hz, 3 đoạn 1×
cách nhau, tiếng stereo chẩn đoán tổng hợp. Mỗi phía 17 thao tác
tua có đo setter/viewport (mỗi thao tác đúng một lệnh, không
tự phát hoặc ghi). Các nút +/− và Shift+Arrow khớp ảnh 110/5,
camera 200 sau che; thêm dãy nút→phím→nút, điểm làm tròn lên,
ngoài lưới, clamp, Source, Draft30. Chỉ 3 POST chủ động
mỗi viewport (Motion60, MP4 60 fps, Draft30); tệp nguồn,
project và MP4 đã nhận giữ nguyên. Sáu cặp tệp thật giống
từng byte, 900 khung/phía; Motion60 và MP4 (180 hình/tệp)
đúng độc lập ID hình thấy được/camera và PTS hữu tỉ.
Draft30 giữ chính xác bitstream cũ: so với phép chiếu 30 Hz
lý tưởng của fixture, 44 slot camera tiến một tick nguồn
(25 slot màn hình thấy được cũng tiến một tick), và slot 52
che kín sớm theo chính sách cũ khi camera vẫn ở dấu 149.
Đây là quan sát riêng về đường dựng Draft30 không thay đổi,
không phải cam kết nhịp lý tưởng hay sửa mask. Tất cả slot
nguồn mất tracking và slot che sớm có vùng marker RGB0,
ROI trên/trái max0; camera vẫn hiện riêng. Âm thanh giải mã
đối chiếu với lát mẫu vật lý độc lập, 144.000 mẫu/ch được
container trình bày, 144.384 mẫu/ch giải mã gồm padding AAC,
giữ nguyên từng byte ở các tệp thử.

**Tiếp theo:** Đo tua/phát và ghi khi cuộn/kéo cửa sổ thật
trên máy Mac cloud được phép, tách riêng nợ nhịp Draft30 và
mask bám. Không suy ra tốc độ, FPS, độ trễ hoặc thu native
từ kiểm tra ảnh dừng Web/Linux.


### 26/12 · 0.5.151 preview: đúng hình khi vào lại Draft từ khoảng bị cắt

**Vấn đề:** Kéo Seek trong Motion Draft60 đã dựng: khi giữ ở
khoảng đã bỏ, hình đang dừng còn ở điểm giữ lại trước; nhả tại
khoảng đó thì chuyển sang Source đúng như thiết kế. Sau đó
bấm Draft phải tới đầu đoạn giữ lại kế tiếp. Ở biên 65/60,
tọa độ logic đúng nhưng lệnh lúc tải video trên Web bị chuẩn
hóa thành 1,083 s, hiện màn hình/camera 105 của đoạn trước thay
vì 144. Biên 98/60 tương tự hiện hình/camera 176 của đoạn hợp
lệ trước, trong khi đầu đoạn mới cần màn hình đã che kín và
camera 210. Đây là chọn nhầm ảnh dừng, không phải lỗi che
tracking của tệp dựng hay lời khẳng định rò rỉ dữ liệu tổng quát.

**Đã làm:** Chỉ khi người dùng bấm vào Draft60 Web đang xác
nhận từ Source đã tải ở đoạn bị bỏ, có đầu đoạn giữ lại kế
tiếp và phép đổi ngược tick 60 Hz khớp chính xác, lưu một
đích trình bày dùng một lần. Khi callback tải thuộc instance
hiện tại, so khớp URL/dự án/tọa độ nguồn/tick của app, còn tạm
dừng và không có job/lỗi/mất kết nối, dùng lệnh nhảy ms đầu
tiên trong hình như 0.5.131/0.5.141. NSH .9 onLoad không đưa
ID tài nguyên; đây là kiểm tra trạng thái app hiện tại và các
ca giữ phản hồi đã thử, không phải bằng chứng chống mọi
callback đến trễ hoặc lặp tùy ý. Vẫn chỉ một lệnh seek ở callback,
tọa độ nguồn/cắt giữ nguyên; nhập lại mode, kéo/tua, Play,
dựng lại, đổi project/URL, lỗi hoặc reconnect bỏ ý định cũ.
Không sửa Go, thao tác scrub trước lúc vào lại, Source→Draft
từ điểm giữ lại (kể cả điểm chính xác 2,4 đã có nhịp làm tròn
xuống trước đây), điểm ngoài lưới, đuôi bỏ, Draft30, native,
renderer, camera, audio, mask hoặc nợ tracking. Không suy ra
khung mới ở đoạn quá ngắn đã làm tròn mất hoặc EOF.

**Nghiệm thu:** Web/Linux NSH .9 thật ở 1280×780 và 1024×660,
nguồn/camera 300 hình 60 Hz có mã hình độc lập và tín hiệu PCM
stereo chẩn đoán tổng hợp, bốn cảnh giữ lại cách nhau. Mỗi
viewport: ba thao tác kéo thật (giữ trong gap không đổi picture
hoặc thêm seek; thả Source), bảy lần vào Draft có đúng một
setter sau metadata. Biên làm tròn lên 31/60 vẫn 72; hai biên
làm tròn xuống lần lượt 1,083→1,084 (105→144) và
1,633→1,634 (176→camera 210, màn hình 0). Giữ phản hồi HTTP
media có xác thực và đối chiếu nội dung file thật: resize
không mất mục tiêu đang sở hữu (144), Source mới giữ Source
2,4 và Go mới giữ 0,079, không có seek Draft muộn; một thao
tác sửa Drop shadow thật và Undo khi giữ phản hồi, đúng hai
POST sửa có chủ đích, Source 2,4 giữ nguyên, model Undo
khớp. Trước sửa có chủ đích project và nguồn/MP4 cũ giữ nguyên
pin, sau Undo model khôi phục và nguồn/MP4 cũ vẫn nguyên pin.
Chỉ ba POST render/export chủ động và hai POST edit/Undo mỗi
viewport, không tự phát hoặc ghi do đổi mode/tua.

Sáu cặp MP4 thật/790 khung/phía (Motion60, MP4 60, Draft30
mỗi viewport), giống từng byte. Motion60/MP4 mỗi 158 khung
đúng PTS hữu tỉ và mã hình thấy được/camera độc lập. Draft30
giữ bitstream cũ; so với chiếu floor lý tưởng có 54 slot
khác mỗi file (52 tiến một tick nguồn, hai biên chuyển sang
cảnh tiếp sớm, 30→72 và 105→144), không sửa nhịp Draft30.
Tất cả 300 slot thuộc vùng mất tracking mỗi phía có vùng
marker và ROI trên/trái RGB0, camera vẫn hiện riêng. PCM
độc lập theo lát nguồn vật lý: 126.400 mẫu/ch logic,
126.384 mẫu/ch trình bày theo container, 126.976 mẫu/ch
giải mã gồm padding AAC mỗi file; khớp từng mẫu có dấu.
Không khẳng định toàn hình đen, FPS, độ trễ, tốc độ toàn app
hay thu thật macOS.

**Tiếp theo:** Kiểm tra vào lại Draft và AVPlayer/capture
khi cuộn/kéo cửa sổ thực trên máy Mac cloud được phép; nhịp
Draft30, điểm giữ lại khác và tracking mask là phạm vi riêng,
không cần thay renderer trong bản sửa này.


### 26/12 · 0.5.152 preview: chỉ dựng quỹ đạo vòng nhấn khi tắt con trỏ

**Đã làm:** Nếu bật Click highlights và tắt Show cursor, bộ dựng chỉ
tính quỹ đạo/vòng nhấn và tuổi hiệu ứng; trước đây tính cả con trỏ nội
suy/làm mượt không dùng. Đường cũ nguyên vẹn khi bật con trỏ (riêng hoặc
cùng vòng nhấn), tắt cả hai vẫn bỏ qua như trước. Giữ nguyên kiểm dữ
liệu, thứ tự sự kiện, đồng hồ nguồn/đầu ra, zoom, webcam tránh điểm nhấn,
mask, tiếng và đồ họa vòng nhấn.

**Đo riêng Python trên Linux:** fixture 300s đầu vào dày 120 sự kiện/s,
60 fps có trung vị CPU theo cặp .172 (16/16 giảm), fixture 90s đầu vào
cắt/đổi tốc độ, 30 fps .215 (15/16 giảm; một ngoại lệ chậm hơn), lô
64 lần ngắn 10s/15 fps .230 (16/16 giảm). Đã loại thử nghiệm rộng vì
đường mặc định không đạt ngưỡng; phiên bản hẹp giữ nguyên mã đường cũ,
lượt đầu đo đối chứng hỗn hợp vẫn nhiễu, lần xác nhận theo kế hoạch cho
trung vị CPU kết hợp 1.0962 (khoảng .706–3.110, chỉ 4/16 giảm),
wall 1.101; đối chứng chỉ con trỏ hỗn hợp 1.0718 (4/16 giảm). Cùng
mã nhưng chưa chứng minh nguyên nhân biến thiên hay rằng độ trễ không
tăng. Smoothing .8 trong bài đo; các số theo quy trình xen kẽ AB/BA và A/A,
giữ cả lần thất bại. Đỉnh bộ nhớ cấp phát Python được truy vết giảm
4.127.328→1.792.256 B và 543.536→211.448 B ở hai fixture dài khi
chỉ bật vòng nhấn; RSS tách riêng không đo được giảm. Không phải đo
thời gian dựng MP4, độ mượt phát, RAM cả app hay macOS.

**Học từ mã nguồn mở:** FFmpeg n8.0, commit
`140fd653aed8cad774f991ba083e2d01e86420c7`,
[split.c](https://github.com/FFmpeg/FFmpeg/blob/140fd653aed8cad774f991ba083e2d01e86420c7/libavfilter/split.c#L70-L95),
LGPL-2.1+ theo tiêu đề tệp: chỉ chuyển dữ liệu đến đầu ra còn tiêu thụ.
Mã Stillframe chỉ bỏ phần quỹ đạo không dùng, không sao chép/chạy mã
upstream hay thêm phụ thuộc. Xem MAINTENANCE để biết ngưỡng và nhiễu.

**Kiểm chứng:** Luồng thật NSH .9 Web/Linux Chromium sandbox, hai cỡ
1280×780 và 1024×660: bật/tắt hai hiệu ứng, Undo, dựng Motion60 và
MP4 60 fps. Mỗi cỡ/mỗi phiên bản 15 POST200, gồm 6 lần chỉnh/Undo có
chủ đích và 9 lần dựng/xuất; không tự lưu ngoài các thao tác. 18 cặp
file Web và 12 cặp trực tiếp (cả GIF), 5.175 khung/mỗi phía, đều trùng
từng byte; filter graph/tệp đồ họa trực tiếp cũng trùng. 1.140 khung
trùng che đen vùng dấu nguồn và vùng trên/trái đo riêng, không bao
gồm webcam/vòng nhấn cố ý hiện. Camera tránh điểm nhấn vẫn đổi vị
trí cả khi hai hiệu ứng tắt; vùng dấu nguồn bị webcam che hoặc zoom
cắt không được tuyên bố đọc đủ. Hình và mốc 60 fps đúng trên ca
đọc được; Draft30 và GIF15 còn các lệch lấy mẫu cũ, đầu ra không đổi.
Âm PCM ký hiệu tổng hợp đối chiếu độc lập từ các mẫu nguồn giữ lại,
4.176.000 mẫu khai báo/4.187.136 mẫu giải mã mỗi kênh/mỗi phía.
Không thử ghi hình, phát native hay phần bám vùng mask trên Mac.

**Tiếp theo:** Chỉ mở rộng sang đường dựng khác nếu có bằng chứng
độc lập; giữ kiểm thử Mac và độ mượt cuộn/kéo cửa sổ là phần riêng.

### 27/12 · 0.5.153 preview: giữ Draft khi Update cue không đổi

**Đã làm:** Sửa đúng thao tác Update cue phụ đề nhập tay đang chọn.
Chỉ trở về sớm nếu start/end bằng chính xác, text sau trim bằng
text lưu, cue có đúng ba trường đã biết và danh sách đã được sắp
theo start. Chuẩn hóa khoảng trắng nhập cục bộ, không commit, lưu,
tua, đổi Source/Draft, Play/Pause hoặc tăng lịch sử. Các cue chưa
chuẩn hóa (gồm text lưu còn khoảng trắng, trường phụ, danh sách
chưa sắp), Add kể cả trùng, sửa thật và Undo vẫn theo đường cũ.
Không sửa thuật toán nhận dạng tiếng nói, dựng video hoặc bám mask.

**Đã kiểm chứng trên Web/Linux:** Ca tổng hợp 300 hình nguồn và
webcam có mã riêng, ba đoạn giữ lại, 3,5 giây/210 hình, phụ đề tay
và một đoạn Sensitive mất dấu. Ở 1280×780 và 1024×660, .152 nhấn
Update hai lần không đổi làm mất Draft đã xác nhận: từ .350s đang
dừng trở về Source .200s, và từ đoạn đang phát về Source 3.700s
đang dừng. Mỗi lần gửi thêm một POST project; bridge vẫn giữ
revision, file preview và file project. Không mất dữ liệu trên
đĩa. .153 giữ video và vị trí/phát, không thêm POST/seek/load;
bỏ hai lần lưu trùng và hai lần dựng lại do người thử phải chọn
sau lỗi trên mỗi viewport. Sửa thật text và Out của cue vẫn một
lần lưu, Undo một lần lưu. 12 cặp Draft60/MP4 theo ý định tương
ứng, 2.520 hình/mỗi phía, trùng từng byte. Hình đã giải mã theo
n/60, mã hình nguồn/webcam đúng các đoạn giữ lại, 1.080 khung
mask có dải mã nguồn/vùng trên-trái RGB0; webcam và chữ phụ đề
cố ý hiện không nằm trong bảo đảm che nguồn. Chữ trên nền đen
hiện đúng 60→33→60 khung khi sửa Out rồi Undo. Mỗi phía
2.016.000 mẫu âm khai báo và 2.027.520 mẫu giải mã/kênh gồm phần
đệm AAC, khớp đối chiếu PCM ký hiệu độc lập từ mẫu vật lý.
Tám ca hồi quy headless gồm Source, Draft, sửa text/range riêng,
Add trùng và dữ liệu legacy. Chưa kiểm chứng ghi hình hoặc phát
native trên Mac.

**Tiếp theo:** tiếp tục kiểm tra tương tác editor và độ mượt theo
luồng thực; không đổi đường phụ đề tự động hay tracker mask chỉ để
tăng số bản phát hành. Xem MAINTENANCE về mã nguồn tham khảo và
giới hạn thiết bị.

### 27/12 · 0.5.154 preview: chọn đúng hình 30 fps sau một đoạn Trim

**Đã làm:** Mở đúng điều kiện mới cho **một** đoạn gốc 1× bắt đầu
sau mốc 0 ở đường Natural H.264 Draft30/MP4 thủ công 30 fps đã
đủ điều kiện lưới màn hình hoặc màn hình + webcam cũ. Mốc In/Out
phải đúng bằng phân số thập phân trên lưới 30 Hz và microgiây,
nguồn có đồng hồ metadata 60 Hz H.264 phù hợp; không xem metadata
là chứng minh CFR. Nếu có tệp sự kiện thì hai hiệu ứng con trỏ/
vòng nhấn phải được đặt tắt rõ ràng. Phục hồi timebase 1/60 sau
khâu chọn hình và đổi đồng hồ hiện có, không sửa chọn In/Out, không
tua mới, không thay bộ ghi. Mask, zoom, caption, hiệu ứng/codec
khác, nguồn lệch lưới, tốc độ khác, split, nhiều đoạn, 60 fps,
GIF và các ca không đủ điều kiện giữ đường trước đây. Không chỉnh
phần bám mask.

**Học từ mã nguồn mở:** FFmpeg n8.0 commit
`140fd653aed8cad774f991ba083e2d01e86420c7`,
[vf_fps.c](https://github.com/FFmpeg/FFmpeg/blob/140fd653aed8cad774f991ba083e2d01e86420c7/libavfilter/vf_fps.c#L245-L294),
LGPL-2.1+; chỉ tham khảo ý tưởng làm tròn PTS đến lưới đầu ra và
chọn hình. Không chép/chạy mã upstream hoặc thêm phụ thuộc.

**Kiểm chứng:** Ở Web/Linux NSH .9 thật 1280×780/1024×660, Trim
từ .2 đến 1.2 giây trên nguồn và webcam tổng hợp 60 Hz. Cả mỗi
Draft30/MP4 30 trước đây sai 20/30 mã hình màn hình và webcam so
với lưới đã chiếu lý tưởng: hình đầu #13 thay #12, 29 bước nguồn
gồm 6 bước 1 tick, 17 bước 2, 6 bước 3. Bản mới đúng #12,#14,…,#70,
29 bước đều 2 tick; n/30 PTS đúng cả hai. 4 cặp đầu ra mong đợi
thay đổi, 28 cặp đối chứng Web trùng từng byte gồm Draft/MP4 60,
toàn nguồn, Undo và các ca mask riêng. Mỗi bốn ca trên mỗi phía
đúng 10 POST200 gồm 2 edit/Undo và 8 dựng/xuất chủ động; các file
nguồn, bản xuất trước được giữ nguyên. 1.488 hình mỗi phía, 180
slot che kín kiểm vùng mã nguồn và trên/trái RGB0, webcam hiện
riêng. Ca mask Trim60 cũ sai đúng hình đầu #13 thay #12, các hình
còn lại đúng; 30 fps có sai lệch lấy mẫu cũ, toàn bộ file mask
giữ byte cũ. Không tuyên bố sửa nhịp mask hay bảo mật toàn hình.

Kiểm dựng trực tiếp 27 cặp/840 slot, 10 cặp đúng phạm vi sửa;
17 cặp đối chứng ngoài phạm vi giữ từng byte, gồm input tỷ lệ
phân số, lệch lưới, split chạm/rời, tốc độ khác, zoom, caption,
Warm, con trỏ/vòng nhấn bật, mask, camera tắt, 60 fps, HEVC và GIF.
Hai dạng VFR có average đúng 60 nhưng hình đã chiếu không đều;
dạng kiểm đối nghịch thứ hai có 20/30 hình ở tick chẵn khác CFR,
đối chiếu chính xác ảnh nguồn và webcam theo PTS vật lý. Dấu âm
stereo 48 kHz so PCM ký hiệu độc lập cho các ca 1× tương ứng;
các file MP4 A/B giữ nguyên âm từng mẫu gồm phần đệm AAC; tổng
Web 1.996.800 mẫu khai báo/1.998.848 giải mã mỗi kênh/mỗi phía;
trực tiếp 1.272.000/1.276.928. GIF vẫn không âm. 9 slot che trực
tiếp RGB0. Bốn ca hồi quy mới kiểm cổng phạm vi, CFR/VFR có tick
chẵn khác, tệp sự kiện không hoạt động và webcam VFR trễ.
Không đo tốc độ dựng/giật lag, FPS ghi thực, phát native hoặc
đồng bộ quay thật Mac.

**Tiếp theo:** giữ phạm vi chỉnh lịch hình hẹp, ưu tiên kiểm
quy trình thực và macOS cloud được phép. Không mở rộng sang mask,
lệch lưới/tốc độ hoặc con trỏ hoạt động nếu chưa có chứng cứ độc
lập. Xem MAINTENANCE về kiểm soát và giới hạn.

### 27/12 · 0.5.155 preview: chọn lại Source/Draft đang phát không gây Pause

**Vấn đề:** Trong NSH .9 Web/Linux, nhấn lại nút Source hoặc Draft
đang được chọn trong khi video thật đang phát gọi chung hàm đổi mode,
làm dừng cùng video dù không đổi URL, không seek hoặc sửa/lưu dự án.
Hai cỡ 1280×780 và 1024×660 tái hiện cả chuột và phím Enter trên nút
đang focus, Draft30 và Motion60, kể cả Source khi đã có Draft.

**Đã làm:** Chỉ hai nút chọn loại player, khi Web đang có instance/URL,
đã tải, app đang ở trạng thái phát, không lỗi/mất kết nối/job/đợi Draft
và mode logic lẫn mode hiển thị đều đúng với lựa chọn, trở về sớm.
Không thay hàm mode dùng khi sửa dự án và không tự Play, seek, render,
lưu hay đổi focus. Chọn mode khác, đang dừng, chưa tải, bận/đợi/lỗi,
native và các chế độ khác vẫn qua đường cũ. Điều kiện bảo thủ là bộ đếm
lỗi Draft của shell phải bằng 0: khi từng có lỗi Draft làm bộ đếm
khác 0 trong instance app này, kể cả phục hồi thành công sau đó,
chọn lại vẫn theo cách cũ. Trạng thái app “đang phát”
không chứng minh từng khung phần cứng đang được trình bày.

**Học từ mã nguồn mở:** Kdenlive v25.08.3 commit
`0b26c25d690af2c2b1a4f520a8d8884b8754962d`,
[monitormanager.cpp](https://github.com/KDE/kdenlive/blob/0b26c25d690af2c2b1a4f520a8d8884b8754962d/src/monitor/monitormanager.cpp#L177-L181)
(GPL-3.0-only OR LicenseRef-KDE-Accepted-GPL, theo SPDX tệp):
monitor đang hoạt động không bị stop khi chọn lại. Stillframe dùng một
player đổi URL và có job dựng riêng, nên chỉ tham khảo ý tưởng,
không chép/chạy mã hoặc thêm phụ thuộc.

**Kiểm chứng:** Bài phát Web dùng video, webcam và PCM chẩn đoán
tổng hợp, kiểm sự kiện thật và video đang tiến đồng hồ. Sáu lần chọn
lại mỗi viewport, gồm hai cách kích hoạt ở Motion60, một đoạn Sensitive
mất dấu và Draft30/Source, không thêm POST, setter seek, reload hoặc pause
trong bản sửa; trước đó cùng nút làm Pause. Chọn khác mode vẫn pause,
chọn lại đang dừng không đổi media. Phản hồi media HTTP thật bị giữ xác
minh trường hợp chưa load và một POST preview Draft30 thật bị giữ kiểm
trạng thái bận, Source vẫn pause và được giữ khi hoàn tất. Các thao tác
chủ động dựng/xuất trong bài mới có đúng năm POST/viewport, không ghi
project. Fixture cuối kéo dài đoạn che để không dùng EOF tự nhiên làm
bằng chứng Pause; không nhận sự kiện ended ở ca kích hoạt đang phát.
Kiểm ID hình nguồn/camera vật lý, PTS hữu tỉ, PCM có dấu, vùng mã
nguồn/trên-trái che kín và byte MP4 A/B; đường dựng/mask không sửa.
Số liệu chi tiết theo biên nhận kiểm thử bản đóng gói; đây không phải
bài đo độ trễ, FPS phát, RAM/CPU toàn app hay kiểm tra macOS thật.

**Tiếp theo:** Khi có macOS cloud được phép, kiểm riêng chọn mode và
phát/ghi khi cuộn/kéo cửa sổ thật; không suy ra native hoặc sửa tracker
từ bài sửa UI này. Giữ các thử nghiệm mất dấu trước đây.

### 27/12 · 0.5.156 preview: giảm tính lặp khi chuẩn bị nền chuyển màu

**Đã làm:** Chỉ đường tạo PPM nền hai màu RGB hợp lệ, ảnh tĩnh tối đa
384 px theo cạnh dài. Tách phân số theo trục x và y và ba hiệu số
kênh RGB bất biến; giữ đúng thứ tự cộng, nhân và round cũ, tọa độ
bóng đổ, hàm hypot và mọi giá trị pixel. Không thêm cache tồn tại
giữa các lần dựng; đường nền đơn màu và direct helper legacy vẫn
dùng mã cũ. Không sửa UI, graph FFmpeg, clock, audio, webcam hay mask.

**Đo riêng Python/Linux:** Sáu ca canvas 1920×1080, 1080×1920,
1440×1440, mỗi cỡ có/không bóng. Đây là **thời gian CPU tạo một
ảnh PPM thu nhỏ và ghi file cục bộ**, không phải tạo một hình đầy
độ phân giải. Với 16 cặp AB/BA xen kẽ và tám cặp AA mỗi ca, trung vị
tỷ lệ CPU B/A .544/.636, .521/.656, .525/.624 (không/có bóng),
tiết kiệm CPU trung vị theo cặp 39,9/44,8, 49,6/52,7,
90,1/93,5 ms. Ba ca không bóng 16/16 cặp giảm, mỗi ca có bóng
15/16; giữ ba ngoại lệ chậm và khoảng biến thiên AA. Trung vị AA
các ca gradient .877–1.026; đối chứng nền đơn bóng 1.009 và lô
64 ảnh phẳng 1.058, mỗi ca chỉ 7/16 giảm (AA .950/1.084).
Không khẳng định tốc độ đường mặc định hoặc cả pipeline không đổi.
Ngưỡng đã định trước đạt cho mọi ca; toàn bộ 192 cặp AA/AB và
58 ca PPM đối chiếu trực tiếp cũ/mới trùng byte. Trong đo cấp phát
Python tách riêng, ca ngang không bóng 280.397→291.194 B và ca
vuông bóng 512.004→523.809 B; max RSS của tiến trình Python mới
tương ứng 14.464 KiB bằng nhau và 14.592→14.720 KiB (6 cặp mỗi
ca). Đây không phải RAM toàn ứng dụng.

**Học từ mã nguồn mở:** Skia commit
`ae7832b3cf975e1d6a7bad2935d12c80cab235cc`,
[Gradient layout/colorizer](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/src/gpu/ganesh/gradients/README.md#L5-L17)
và [linear gradient setup](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/src/shaders/gradients/SkLinearGradient.cpp#L30-L46),
[BSD-3-Clause](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/LICENSE).
Chỉ ý tưởng tách hình học và nội suy màu; Stillframe vẫn dùng
PPM Python riêng, không chép/chạy upstream hay thêm phụ thuộc.

**Kiểm chứng:** Hồi quy scalar độc lập kiểm cả header/RGB tại
nửa đơn vị làm tròn, delta âm/dương, hai màu bằng nhau, cỡ rất nhỏ,
lẻ, giới hạn kích thước, bóng và fallback. Luồng thật NSH .9
Web/Linux với dữ liệu tổng hợp qua bật/tắt gradient và bóng, màu
thứ hai tùy chỉnh, khung ngang/dọc/vuông, sáu Undo khôi phục model;
dựng Motion60 và xuất MP4 60 fps cho sáu trạng thái, so byte đầu
ra cũ/mới, mã hình màn hình/webcam và PTS hữu tỉ vật lý, PCM ký
hiệu có dấu theo lát nguồn và vùng nội thất nguồn mất dấu không lộ
dấu. Mỗi viewport kiểm 12 sửa/Undo và 12 render/export có chủ
đích, pin tệp nguồn và bản xuất cũ; ảnh thật từ ứng dụng. GIF
đối chứng trực tiếp giữ bytes và clock, không tiếng; vùng nội thất
nguồn che có RGB tối đa 2/5 sau lượng tử palette cũ/mới và
bao phủ sớm thêm một slot trước mốc yêu cầu. Chỉ kiểm
vùng nguồn đã che được lấy mẫu, không hứa nền/camera/toàn hình đen.
Chi tiết theo biên nhận bản đóng gói.

**Tiếp theo:** Đo cả pipeline và playback/capture thật nếu có
máy Mac cloud được phép; không suy ra FPS, độ trễ hoặc tốc độ
xuất/macOS từ ảnh PPM thu nhỏ. Giữ nguyên nợ tracker mask.

### 27/12 · 0.5.157 preview: một lần Space trên canvas phát/dừng một lần

**Đã làm:** Chỉ canvas phát/dừng đang có focus trên Web, không ở
chế độ chọn tâm Zoom, dùng `captureKeys=["space"]` của NSH. Stage
vẫn xử lý Space tại keydown như trước; nền tảng không đồng thời
kích hoạt `onPress` khi nhả chính phím Space không kèm modifier.
Không thêm đồng hồ, trạng thái focus, listener DOM hoặc thao tác
điều khiển video. Phím Enter, click, Stage, nút Play, các phím
modifier, input nhập thời gian, canvas Zoom và native giữ đường cũ.

**Bằng chứng:** 0.5.156 thực tế Chrome/NSH Web ở Source 0,2 s và
Motion Draft 60 ở 0,15 s phát rồi dừng bởi một thao tác Tab đến canvas
và Space; ảnh không tiến. Bản thử scoped chỉ có một sự kiện play và
ảnh tiến. Kiểm tra thực dùng dữ liệu tổng hợp, cả hai viewport,
đang dừng/đang phát, giữ phím/lặp/đổi focus, Source/Draft30/Motion60,
Enter/click/Stage/nút Play, Zoom không focusable và Undo; đối chiếu
đầu ra thực, mã hình/mốc PTS/PCM và vùng nguồn che nội thất được lấy
mẫu, giữ pin nguồn và bản xuất trước. Chi tiết theo biên nhận.

**Học từ mã nguồn mở:** mpv v0.40.0 commit
`e48ac7ce08462f5e33af6ef9deeac6fa87eef01e`,
[phím phát/dừng](https://github.com/mpv-player/mpv/blob/e48ac7ce08462f5e33af6ef9deeac6fa87eef01e/etc/input.conf#L91-L94),
[GPL-2.0-or-later mặc định](https://github.com/mpv-player/mpv/blob/e48ac7ce08462f5e33af6ef9deeac6fa87eef01e/Copyright);
chỉ học ý tưởng một shortcut điều khiển một thao tác phát/dừng.
API đang dùng [NSH v0.9.0 KeyCapture](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/crates/nsh-core/src/keyboard.rs#L125-L143)
với scope focus/modifier chính xác,
[Apache-2.0](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/LICENSE-APACHE).
Không lấy mã, chạy upstream nghiên cứu hoặc thêm phụ thuộc.

**Tiếp theo:** Kiểm tra native trên Mac cloud được phép khi có;
không suy ra độ mượt quay, FPS, độ trễ hoặc sửa lỗi toggle cũ chưa
xác định từ lỗi Space cụ thể này. Giữ nguyên nợ tracker mask.

### 27/12 · 0.5.158 preview: xem đúng ảnh đầu khoảng cách lớn nhất trong Source

**Đã làm:** Chỉ nút “Go to” của báo cáo Motion check trên Source Web
đã tải, chưa lỗi, còn đúng lựa chọn và dự án hiện tại không có
bất kỳ mask nào. Kể cả Highlight hay mask ở rất xa đều bị loại
để không khác đồng hồ đánh giá guide Source. Guide trên Source
không phải che dữ liệu riêng tư. Báo cáo làm tròn mốc vật lý
đến microsecond; nếu mốc không nằm đúng ms, khoảng đo được ≥2 ms
và ms kế tiếp nằm trong thời lượng nguồn, dùng ms đó cho seek trình
bày. Sai số báo cáo tối đa nửa microsecond vẫn nhỏ hơn khoảng
1–999 microsecond của bước làm tròn lên; điểm này nằm trong khoảng
đo đủ dài. Không đổi thời gian logic, phạm vi đo, thuật toán chẩn
đoán, số đếm hay media. Mốc đúng ms, khoảng <2 ms, dữ liệu/mốc
không hợp lệ, Source chưa tải, lỗi, các seek thường và
native giữ cách cũ.

**Kiểm tra tổng hợp thực:** Dùng NSH .9 Web/Linux, hai kích thước,
nguồn 60 Hz đã bỏ ba ảnh: báo cáo 357 mẫu, 356 khoảng, một khoảng
dài 66,666667 ms bắt đầu 1,983333 s. 0.5.157 click vào Go to
00:01.983 khi đang dừng/đang phát và sau khi quay lại Source đều
hiện ảnh vật lý 118 ở 1,983 s; ca hồi quy đòi ảnh 119 ở 1,984 s,
một seek mỗi click, nhãn và mốc báo cáo không đổi. Go thường và
nudge tiếp tục đường cũ; Split phải lưu chính xác 1,983333 s rồi
Undo khôi phục mô hình. Đối chứng khoảng bắt đầu đúng 2 s,
mốc 2,016667 s vốn làm tròn lên và nguồn mẫu 1200 Hz có khoảng
1,666667 ms giữ cách seek cũ. Ca mask ở xa, đúng onset ảnh vật lý,
onset muộn 0,3 ms, chuyển mất dấu tại ảnh đó, đang mất dấu và
Highlight đều phải giữ seek/ảnh/guide cũ ở cả hai kích thước. So
sánh cùng dữ liệu Draft30/Motion60
và MP4, PTS/PCM/mã ảnh độc lập, vùng nguồn che dự phòng được lấy
mẫu, pin nguồn và bản xuất cũ. Biên nhận kiểm thử ghi kết quả thực;
không suy rộng ra mọi nguồn/rate.

**Học từ mã nguồn mở:** GStreamer 1.26.0 commit
d31ce8e5e1aacf8f5e5beabb5c81ce2e4da5c202,
[seek chính xác và keyframe](https://github.com/GStreamer/gstreamer/blob/d31ce8e5e1aacf8f5e5beabb5c81ce2e4da5c202/subprojects/gstreamer/gst/gstsegment.h#L54-L69),
[LGPL](https://github.com/GStreamer/gstreamer/blob/d31ce8e5e1aacf8f5e5beabb5c81ce2e4da5c202/subprojects/gstreamer/COPYING):
chỉ học phân biệt điểm timeline và chính sách tìm ảnh; Stillframe
không thêm backend seek, chỉ chuyển điểm trình bày trong khoảng
đã đo để tránh làm tròn lùi. Không sao chép, chạy upstream nghiên
cứu, thêm phụ thuộc hoặc liên hệ upstream.

**Tiếp theo:** Kiểm tra Mac cloud được phép khi có, gồm dispatch
seek native và quay chuyển động thực. Không suy FPS, độ mượt,
độ trễ hoặc số khung rớt từ ca kiểm tra interval này. Giữ nguyên
nợ tracker mask.

### 27/12 · 0.5.159 preview: giảm CPU tạo nền một màu có bóng đổ

**Đã làm:** Tách đường tạo PPM tĩnh nền một màu RGB có shadow,
chỉ với hình học dương đủ điều kiện, blur thực sự >0 và đoạn liên tục dx≤0 có ít
nhất nửa số cột (tối thiểu tám). Với dy≤0, khoảng cách cũ không
dương sau bán kính, hệ số bóng cũ đầy đủ; với dy>0, max(dx,dy)
bằng đúng dy trên đoạn này. Ghi liền một màu theo hàng; cột
ngoài đoạn vẫn tính đúng hypot/max, hệ số bóng và thứ tự làm
tròn cũ. Không đổi P6/độ phân giải tệp, không cache, không đổi
nền gradient, shadow off, hình học hẹp/ngoại lệ, mask/tracker,
đồng hồ, audio, webcam hay FFmpeg.

**Bằng chứng đo riêng:** Sáu ca đã định trước (ngang mặc định,
ngang 4K, dọc với nguồn ngang và dọc, vuông, Draft ngang), PPM
tối đa 384 px cạnh dài, 16 cặp AB/BA và tám cặp AA mỗi ca.
Trung vị tỷ lệ CPU B/A .249/.253/.264/.334/.258/.231, cả 96/96
cặp thấp hơn, trung vị số ms CPU tiết kiệm theo cặp
25,718/26,118/22,358/22,024/44,625/26,484. Đối chứng lần lượt
no-shadow batch 1,034, gradient-shadow 1,007, gradient-flat
.963, nguồn hẹp 1,025, bán kính lớn .972; không khẳng định
cải thiện ở các đường không sửa. Ngoại lệ và AA được lưu, kể
cả tỷ lệ AA no-shadow batch .675–2.004 (7/8 trong dải định
trước). AA của sáu ca chính có trung vị .963–1.026; tất cả
ngưỡng đã định trước đạt. Truy vết cấp phát Python riêng giảm
10.832/9.874/21.988 byte ở ba ca, trung vị RSS tiến trình Python
mới đều 17.448 KiB ở cả 18 cặp đã quan sát. Chỉ đo bước tạo ảnh
PPM và ghi local, không phải thời gian dựng frame 4K hay xuất.
210 ca trực tiếp cũ/mới: 199 ảnh đầy đủ trùng byte và 11 ngoại
lệ cùng kiểu/thông báo và dữ liệu ghi dở. Bản thử đầu bị loại
vì blur subnormal làm tròn về 0: bản cũ ném ZeroDivisionError
sau header P6 12 byte, bản thử đầu trả raster. Bổ sung guard
blur>0 giữ đúng lỗi cũ; đã kiểm tra lại toàn bộ cùng protocol
với đúng mã sửa cuối, không tải số đo từ bản thử bị loại. Test tham chiếu scalar
độc lập và ca biên phân số/odd/nhỏ/ngoại lệ giữ nguyên.

**Kiểm tra thực:** NSH .9 Web/Linux hai viewport dùng nguồn màn
hình/webcam đánh số và PCM dấu tổng hợp. Nền mặc định, màu tùy
chỉnh, góc, dọc/vuông, padding hẹp, gradient/không bóng đối chứng
và Undo, so đầy đủ Draft60 và MP4 theo từng trạng thái, khung,
PTS và PCM độc lập, vùng nội thất nguồn mất dấu, pin nguồn và
bản xuất cũ. Biên nhận nghiệm thu ghi kết quả thực và giới hạn.

**Học từ mã nguồn mở:** Skia commit
ae7832b3cf975e1d6a7bad2935d12c80cab235cc,
[blit đoạn ngang/alpha không đổi](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/src/core/SkBlitter.h#L50-L55),
[BSD-3-Clause](https://github.com/google/skia/blob/ae7832b3cf975e1d6a7bad2935d12c80cab235cc/LICENSE);
chỉ học ý tưởng gộp đoạn ngang đồng nhất, Stillframe áp dụng
màu RGB được chứng minh từ chính công thức bóng cũ, không lấy
raster/alpha/code upstream, không chạy upstream nghiên cứu hay
thêm phụ thuộc.

**Tiếp theo:** Đo cả pipeline và capture/playback thực khi có
Mac cloud được phép. Không suy ra độ mượt, FPS, RAM ứng dụng
hoặc tốc độ xuất từ số liệu tài nguyên ảnh tĩnh nhỏ. Giữ nguyên
nợ tracker mask.


### 27/12 · 0.5.160 preview: không coi kích hoạt lane bằng bàn phím là vị trí đầu timeline

**Đã làm:** Chỉ Web NSH .9, bốn nền lane Video/Zoom/Text/Mask
cần một tọa độ để chọn mốc nguồn. Trước đây host tạo một nút
focusable từ onPress; Enter/Space tại lane sinh kích hoạt không
tọa độ, ứng dụng vẫn đọc x=0. Bản thử thực trên hai viewport
đang dừng Motion Draft .700 s (ảnh màn hình và webcam #83),
mỗi lane đều tua về #0; Video đổi Range toàn nguồn thành clip
đầu 0–.51 s, Zoom/Mask chuyển Source. Không có thay đổi file
hay POST do các lần kích hoạt này.

Đổi vai trò Web thành nhóm track có tên, bỏ khỏi các điểm Tab
và bỏ qua press clickCount=0. Các clip con chỉ là hình/văn bản,
không phải điều khiển keyboard độc lập. Giữ Go/Seek, In/Out,
Prev/Next cut và First/Next/Previous trong các inspector;
không thêm hành vi chọn clip suy diễn từ bàn phím. Mọi hit
chuột/chạm có tọa độ giữ nguyên logic cũ. Không đổi hành vi
native, đồng hồ, dữ liệu project, renderer, mask/track hay
audio. Source vẫn là hình nguyên với guide, không phải kiểm
chứng an toàn riêng tư của hình gốc.

**Kiểm tra thực:** Bộ kiểm tra mới duyệt Tab/Shift+Tab/AX thực,
giữ mốc vật lý khi thử kích hoạt không tọa độ, dùng các nút
keyboard có tên và hit chuột/chạm thật qua lane/cut/zoom/cue/mask,
Split/Undo và file Draft60/MP4. Kích hoạt DOM không tọa độ ở
nhóm Web mới là đối chứng không trusted, tách khỏi Enter/Space
trusted của bản cũ; không phải bài thử VoiceOver. Biên nhận
nghiệm thu đối chiếu PTS, ID, PCM có dấu, vùng che riêng của
nguồn và pin file. Giữ các ca native headless, không suy ra
hành vi AppKit hoặc thay đổi FPS/tốc độ dựng.

**Học từ mã nguồn mở:** NSH v0.9.0 commit
24aaed6cad66d4456cbaae5145694dd9c1aafae0,
[quy ước PressEvent](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/docs/dev/api-naming.md#L356),
[Apache-2.0](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/LICENSE-APACHE):
phân biệt activate từ keyboard/AT (clickCount=0) và hit có
tọa độ. Stillframe không viết lại nhận diện press của SDK hay
diễn giải vị trí giả, chỉ giới hạn nền tọa độ. Không chép/chạy
upstream nghiên cứu, thêm phụ thuộc hay liên hệ upstream.

**Tiếp theo:** Khi có Mac cloud được phép, đo thật focus/input,
capture và playback trên macOS; giữ nguyên nợ tracker mask.


### 27/12 · 0.5.161 preview: chọn đúng ảnh tại mép cắt 60 fps đủ điều kiện

**Đã làm:** Khi dự án có mask, nhiều đoạn giữ lại 1×, xuất 60 fps
và tất cả mép cắt vừa nằm chính xác trên lưới nguồn đã chiếu
60 Hz vừa biểu diễn được bằng microgiây nguyên, không tua đầu
vào: thay so sánh giây dạng số thực bằng so sánh PTS nguyên.
Đường cũ tại Out .8 s thực nhận t=.79999999999999993,
nên vẫn cho ảnh loại bỏ #48 qua và bỏ ảnh In 1.6 s (#96).
Bản sửa giữ nguyên bộ chiếu, các nhánh xử lý mask trên đồng hồ
nguồn (kể cả blackout khi mất dấu), chuẩn hóa lại AVTB sau
nhánh tracked trước khi chọn đồng hồ đoạn; không đổi tracker,
audio, đồng hồ đầu ra, thông số mã hóa hoặc dữ liệu project.
Không áp dụng cho Draft30, tốc độ khác 1×, mép lẻ/sub-frame,
đoạn đơn, tua đầu vào, hay thay thế đường unmasked hiện có.
Ảnh che nguồn vẫn được kiểm tra; Cut không phải bảo đảm
che dữ liệu riêng tư. Ảnh đã chiếu ở nguồn VFR có thể giữ
ảnh qua mốc, không chứng nhận từng ảnh capture thực.

**Kiểm tra:** Hai viewport thực NSH .9 dùng cùng nguồn tổng hợp
360 ảnh đã đánh số + webcam riêng + PCM stereo có dấu,
ba đoạn [0,.8),[1.6,2.4),[3,5.5). Tại tick 48 (PTS 4/5 s)
Motion Draft60 và MP4 thủ công cũ cho screen/camera #48,
bản sửa #96; cạnh #47/#97 giữ nguyên. Cả hai trạng thái mute
cho cùng file ở từng phiên bản; PTS n/60, thời lượng,
PCM độc lập và vùng che nguồn giữ nguyên. Đối chiếu thêm 18
cặp dựng trực tiếp: 9 ca đủ điều kiện (CFR, cạnh tick lẻ,
đoạn ngắn, chạm mép, VFR, nguồn 60000/1001, camera đến muộn,
mask đứng, chuyển động/mất dấu, blur/highlight) sửa 13 sai
lệch lưới oracle thành 0; 9 ca ngoài phạm vi byte trùng.
Ở 1.797 slot trước mã hóa lossless kiểm tra riêng,
chỉ đúng 13 slot cần sửa khác từng byte; các slot khác trùng.
Đầu ra H.264 có thể thay điểm ảnh lân cận vì dự đoán liên khung.
Bốn cặp trực tiếp bổ sung đặt mask toàn màn hình hoặc Sensitive
mất dấu bắt đầu đúng In 1.6 s: cả 48 slot được che mỗi file
(tổng 192 mỗi bản), marker nguồn RGB0, ảnh webcam đổi #48→#96
tại seam. Composed graph lossless RGB0 ngoài vùng webcam có
biên an toàn; H.264 cũ còn dư mức 2 ở hai bản nháp (candidate
0 trong cùng vùng). Đây là kiểm tra fixture, không chứng nhận
toàn bộ mask.
Không tuyên bố sửa toàn bộ mép cắt, bảo mật mask, FPS hoặc
hiệu năng native.

**Học từ mã nguồn mở:** FFmpeg tag n7.1.6,
[select dùng t từ PTS nhân timebase](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/f_select.c),
[đồng hồ setpts](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/setpts.c),
[LGPL-2.1](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/COPYING.LGPLv2.1).
Chỉ đối chiếu ý nghĩa timestamp; dùng đồ thị và bộ mã hóa hiện
có của Stillframe, không chép/chạy mã nghiên cứu upstream,
thêm thư viện hay liên hệ dự án.

**Tiếp theo:** Kiểm tra các mép lẻ và nguồn VFR dài một cách
riêng biệt; không nới điều kiện nếu chưa có oracle. Mac cloud
build/ghi hình/độ mượt thực vẫn chưa có môi trường xác minh.


### 28/12 · 0.5.162 preview: giữ Draft đã xác nhận khi Auto from clicks không đổi dự án

**Đã làm:** Web NSH .9 trước đây thay model và xóa URL Draft mỗi lần
nhận kết quả Auto from clicks, dù bridge xác nhận không thay đổi gì.
Chỉ giữ Draft đã có profile/attempt khớp owner khi sau khi lưu,
status và dự án hiện tại khớp chính xác toàn bộ (kể cả trường
chưa biết; thứ tự JSON khác cũng không nhận nhánh tối ưu), cùng
editor, epoch, slot, source/Draft URL, rev và không dirty/offline/
đang render/phiên không xác nhận. Không đổi endpoint, thuật toán
tạo zoom, dữ liệu ghi, renderer, audio hay tracker. Nút Auto vẫn
gửi đúng một yêu cầu, chủ động dừng và bỏ chọn zoom như cũ.
Draft legacy không có attempt, native, status khác hoặc không
xác nhận tiếp tục dùng đường thay model trước đây.

**Kiểm tra:** Hai viewport thực .161 tại Draft 60 .805 s
(screen/webcam #96) chuyển sang Source 1.605 s và Draft bị vô hiệu
dù file/mtime/inode, project và toàn status/slot/rev đều trùng.
Bản sửa giữ node và ảnh hiện tại, không thêm seek hoặc render.
Bài test thực cũng kiểm tra lỗi đọc events, đáp ứng thật giữ lại
trong khi người dùng chủ động chọn Source, thao tác Auto thực sự
xóa zoom và Undo; đối chiếu file đầu ra, ID/PTS, PCM có dấu và
vùng che nguồn. Không kết luận cho mọi lần thay đổi qua client
ngoài ứng dụng sau snapshot, hiệu năng tổng thể, native hay bảo mật.

**Học mã nguồn mở:** NSH v0.9.0 commit
24aaed6cad66d4456cbaae5145694dd9c1aafae0,
[Video props và sự kiện](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/website/docs/web-view-and-video.md#L569-L590),
[Apache-2.0](https://github.com/longbridge/nsh/blob/24aaed6cad66d4456cbaae5145694dd9c1aafae0/LICENSE-APACHE).
Tách thay đổi `src`, trạng thái dừng và đồng hồ player; ứng dụng
chỉ giữ quyền sở hữu đã xác nhận, không viết lại Video SDK hay
chép/chạy upstream nghiên cứu, thêm phụ thuộc hoặc liên hệ.

**Tiếp theo:** Kiểm tra riêng các ca thật thay đổi project, khả năng
phục hồi media, tiếp tục đo chuyển động trên Mac cloud được phép
khi có; không nới guard mask hoặc suy ra thời gian ghi/hiệu năng native.


### 28/12 · 0.5.163 preview: lưới ảnh đã chiếu cho đoạn 1×/4×

**Đã làm:** Với dựng Natural H.264 60 fps chỉ có nguồn màn hình,
các đoạn 1× và 4× có mép nguồn đúng tick 60 Hz và microgiây,
thời lượng/offset đầu ra nguyên tick 60 Hz, mốc nguồn ≤ 24 giờ,
không tua đầu vào: khôi phục lưới 1/240 s sau chọn ảnh và
đổi đồng hồ, trước lọc FPS cuối. Trước đó lượng tử hóa AVTB
có thể chọn ảnh chiếu kế tiếp ở điểm nửa tick. Không đổi
đồng hồ chọn đoạn, âm thanh, duration, PTS đầu ra, 1/120
cho các tốc độ cũ, hay các đường có camera, mask, zoom,
caption, event kể cả không bật con trỏ, tốc độ khác/đoạn
4× đơn, codec khác và mép lẻ. Meta 60 fps không phải CFR;
vẫn dùng chiếu PTS nguồn thật (kể cả VFR giữ/bỏ ảnh).

**Kiểm tra:** Hai viewport NSH .9 thực cùng thao tác In/Out
1.2–2.4 s → 4× → Motion Draft60 / xuất MP4 → Undo. Trước sửa
12/18 tick trong đoạn tăng tốc chọn ảnh chiếu muộn một tick
ở từng đầu ra 60fps; ảnh theo lưới ngoài đoạn giữ nguyên. Đối
chiếu riêng nguồn CFR và VFR avg60 không đều, cả đoạn giữ liền
và có khoảng bỏ; so với oracle PTS độc lập của lưới đã chiếu,
không phải khẳng định mọi ảnh capture nguồn đều có timestamp
đúng lưới. Giữ nguyên kiểm tra PCM có dấu, PTS/duration,
đầu ra Undo và các đường loại trừ. Không tuyên bố sửa đồng bộ
camera, tracker, capture native hay hiệu năng toàn ứng dụng.

**Học mã nguồn mở:** FFmpeg n7.1.6
[fps chuyển PTS sang time base đầu ra và chọn frame theo tick](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/vf_fps.c#L225-L291),
[LGPL-2.1 hoặc mới hơn](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/COPYING.LGPLv2.1).
Chỉ đối chiếu ý nghĩa đồng hồ và lựa ảnh khi làm tròn; không
chép/chạy upstream nghiên cứu, thêm phụ thuộc hay liên hệ.

**Tiếp theo:** Đo capture/native khi có Mac cloud được phép; không
nới điều kiện sang VFR camera, mask hay các tốc độ lẻ chưa chứng minh.


### 28/12 · 0.5.164 preview: giữ tín hiệu âm thanh đoạn 1,5×

**Đã làm:** Một đoạn nguồn 20 ms (960 mẫu ở 48 kHz) chỉnh
1,5× có thể bị atempo trả 0 mẫu; 640 mẫu đầu ra trở thành
im lặng. Chỉ với tối đa 8 đoạn hiệu dụng 1,5×, số mẫu
nguồn làm tròn dương ≤960 và số mẫu đầu ra làm tròn dương
≤640, thêm đuôi
3.200 mẫu số 0 sau bước cắt nguồn, trước atempo. Giữ nguyên
số mẫu đầu ra, không trộn mẫu đã cắt hoặc đổi đồng hồ hình/
mask. Đường .5×/4×, 961 mẫu trở lên, các tốc độ khác và
quá 8 đoạn giữ cách cũ. Không khẳng định phục hồi chất lượng/
cao độ nguyên bản hoặc mọi đoạn ngắn.

**Kiểm tra cần giữ:** Ca Web/Linux hai viewport chọn thật
1,20–1,22 s → 1,5× → Motion60/MP4 → Undo, đối chiếu
PCM có dấu từ vùng nguồn thật (không nhạc), mẫu cắt bỏ hai
bên, vùng im lặng thật, đoạn dài/ngoài ngưỡng, hình/mốc PTS
giải mã và các file đã lưu. Học khái niệm FFmpeg n7.1.6
[fragment/flush](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/af_atempo.c#L898-L971)
([LGPL-2.1+](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/COPYING.LGPLv2.1)),
không chép/chạy upstream nghiên cứu, thêm phụ thuộc hoặc liên hệ.
Chưa xác minh native/macOS, cảm nhận nghe, hiệu năng hay độ mượt capture.

### 29/12 · kiểm thử split ở mốc ổn định 0.5.164 (chỉ mã test)

**Đã chứng minh:** cùng đồ thị/đầu vào/đồng hồ xuất, chính bản .164 từng
tạo lại đúng hash MP4 lỗi lịch sử của ứng viên .165. Sai khác 11 hình /
69 giá trị YUV tối đa 1; PCM và PTS giữ nguyên. Kiểm tra riêng x264 trên
đầu vào raw cố định cũng có biến thiên ở 4 luồng; chưa chứng minh nguyên
nhân nội bộ hay đảm bảo ở 1 luồng. Giữ .165 HOLD; không sửa mã chạy ứng
dụng, thread/DSP/mask/camera, không tăng phiên bản.

**Kiểm thử:** tách ảnh YUV/PTS/PCM float trước mã hóa kiểm tra chính xác
khỏi ảnh H.264/AAC thực, giữ toàn bộ trường hợp cũ và thêm đánh dấu ID
vật lý trên toàn bộ ca. So đồng hồ packet, số mẫu/ảnh/độ dài, PCM AAC
giải mã, ID dự kiến theo cách chiếu 30 Hz cũ và ngưỡng sai số ảnh tổng hợp
cố định từ thử nghiệm trước; giữ ca âm lỗi hình/âm thanh/PTS. Không xóa
kết quả đỏ của so hash mất dữ liệu cũ; in từng kết quả và giữ chế độ
`--legacy-exact-lossy`, `--baseline`, `--diagnose`. Không khẳng định
sửa cadence 2x, chất lượng cảm nhận, tính riêng tư tổng quát hay native.

**Ca âm tính sai đoạn:** tái lập điều kiện cũ thất bại với 67 gói hình
khác thứ tự mã hóa nhưng đủ 112 mốc trình chiếu và thời lượng giống hệt;
ID vật lý sai (mốc 30: 60→63), raw khác. Chỉ ca cố ý sai nội dung này
so mốc PTS/thời lượng đã sắp xếp, đầu/cuối và số hình; các đối chiếu
tích cực, actual/instrumented, âm thanh và timestamp-only vẫn so toàn bộ
đồng hồ packet nghiêm ngặt. Giữ dữ liệu tổng hợp khi test thất bại để
điều tra, dọn khi thành công. Không sửa mã chạy hay tăng phiên bản.



### 28/12 · 0.5.165 preview: khôi phục lưới hình 2× khi đồng hồ xuất vốn đã chính xác

**Đã làm:** Ca 1×/2×/1× [0,1.2), [1.8,3), [3.6,4.8)
có offset cuối 1.7999999999999998 nhưng biểu thức FFmpeg hiện
có xuất đúng 1.8. Mốc raw float khác khiến guard cũ không bật
time base 1/120. Giữ nguyên guard cũ, thêm nhánh hẹp cho đúng
tập tốc độ {1,2}, riêng màn hình H.264 Natural 60 fps theo
điều kiện tuần tự đang có, tối đa 24h, không asset event kể
cả tắt, mask/camera/mic rời/zoom/caption. Mọi biên nguồn là
tick 60 Hz và microsecond nguyên, độ dài đầu ra là tick 60 Hz
nguyên; offset phải đúng chuỗi cộng float hiện có từ Cut.stop,
và các chuỗi định dạng start/end/offset/stop phải bằng chính
xác phân số. Không tolerance hoặc đổi biểu thức/mốc chọn ảnh.
Không mở rộng guard 1/240 hoặc các đường khác.

**Đã chứng minh nguyên nhân:** Replay riêng graph ổn định
không đổi có byte giống hệt file cũ; thêm chỉ time base 1/120
tại vị trí cũ sau select/setpts làm 26/180 ID hình CFR và
14/180 ID hình đã chiếu của nguồn VFR avg60 không đều trở
về oracle. PTS và PCM có dấu giữ nguyên. Không suy ra cadence
VFR vật lý từ metadata. Ca caption cùng mốc vẫn bị loại trừ,
không khẳng định đã sửa nó. Bài thật Web chọn giữa 1.8–3 s,
2× → Motion60/manual60, Go 1.205 và Undo; giữ source/prior
export. Kiểm test_emitted_speed_grid và test_speed_grid,
các ca biên lệch, offset giả, hai lưới cũ và mask/caption/
event/camera không đổi. Chưa xác minh capture native, FPS
cảm nhận, tốc độ hay bảo đảm riêng tư.

**Học mã nguồn mở:** FFmpeg n7.1.6
[vf_fps.c chọn hình theo timestamp](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/vf_fps.c#L249-L291),
[LGPL-2.1+](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/COPYING.LGPLv2.1).
Không chép/chạy upstream nghiên cứu, thêm phụ thuộc hay liên hệ.

**Tích hợp lại trên mốc .164/#138 (29/12):** HOLD trước đây được giữ trong
lịch sử kiểm thử; bộ kiểm tra split riêng đã được chấp nhận trên .164,
giữ nguyên ba file test/helper/CLI khi tích hợp lại. Không đổi thread,
encoder, tiêu chuẩn test hay bộ xử lý mask. Lặp lại đối chiếu nguồn tổng
hợp thật cho thấy CFR 26→0 và VFR chiếu 60 Hz 14→0 sai ID mỗi 180 hình
trên hai đường xuất; 15 ca đối chứng không thuộc đường mới giữ nguyên
đồ thị, byte file, ID, PTS và PCM. Hai viewport Web/Linux điều chỉnh tốc
độ thật, Motion60/MP4 và Undo: 24 MP4/4.896 hình, 104→0 sai ID trong
bốn file đã đổi tốc độ; tám cặp đầu/Undo giữ nguyên byte file, PCM có
dấu và PTS khớp ở mọi cặp. Không coi đây là sửa cadence có caption,
độ mượt thu thật, tốc độ xử lý, tính riêng tư tổng quát hoặc native.


### 29/12 · Bổ sung lại kiểm tra ASS-index (chỉ test, vẫn 0.5.165)

Khôi phục kiểm tra sáu cỡ cue/đoạn cắt sinh từ seed cũ, tối đa 1.500 đoạn/5.000 cue yêu cầu, trên API đồng hồ khung hình 7 tham số hiện tại ở 15/30/60 fps. Lỗi TypeError lịch sử do API 5 tham số đã cũ xảy ra trước phép so sánh, không phải một kết quả đạt. So sánh byte ASS đầy đủ với baseline cùng API và kiểm tra độc lập từng tick chính xác, khoảng nguồn nửa mở, thứ tự cue/giao đoạn cắt, mốc centisecond, Unicode và xuống dòng. Sáu đối chứng âm sửa bản ASS phải bị từ chối, gồm cả gộp hai giao đoạn kề nhau mà không đổi tập cue đang xuất hiện ở các tick. Giữ các kiểm tra render thực, không ngưỡng tốc độ, không sửa renderer/audio/mask, không tăng phiên bản ứng dụng và chưa xác nhận native/macOS.


### 29/12 · 0.5.166 preview: lưới hình khi đóng caption trên khung trần

**Phạm vi:** Cùng nguồn H.264 nominal 60 Hz, ca chỉnh {1,2}
có các biên nguồn 60 Hz/microsecond nguyên, độ dài đầu ra nguyên
tick, chuỗi offset và mốc xuất chính xác theo guard .165, tối đa
24h. Thêm cờ riêng chỉ cho Natural H.264 60 Draft/manual có caption
hợp lệ, chỉ màn hình, không seek/event/mask/zoom/camera/mic hoặc
asset bị bỏ qua. Sau tính hình học đã xác thực, bắt buộc padding/
bo góc/viền bằng 0, tỷ lệ nguồn/đích chính xác bằng tích chéo
nguyên, layer phủ đủ chiều rộng/cao. Không nới guard cũ hoặc
đường 1/240/khung có trang trí, không đổi chọn nguồn, đồng hồ
ASS/SRT, audio hoặc mask. Chỉ dùng lại 1/120 ngay trước fps60.

**Bằng chứng:** .165 Web/Linux thật hai viewport trên nguồn
tổng hợp CFR/VFR có 160 lệch ID đã chiếu, chỉ 8 file caption-on
đã đổi tốc độ; 26/180 CFR, 14/180 VFR mỗi file. Cùng nguồn
caption-off và đầu/Undo không lệch; cue nửa mở, PTS và PCM có
dấu đúng. Đối chiếu graph/encoder riêng khôi phục 26→0, 14→0
và ca biên strict 195 hình 30→0, toàn vùng caption trước mã
hóa giữ nguyên, ASS/glyph hiện đúng tick và độ rộng, PTS/PCM
khớp; pixel H.264 mất dữ liệu không nhất thiết đồng nhất. VFR
là ảnh đã chiếu từ PTS vật lý, chưa xác nhận cadence native.

**Kiểm tra:** Giữ bài clock caption và supplemental ASS-index
7 tham số đã bổ sung #140, kiểm thử captioned_speed_grid,
cặp thực Source→chọn 1,8–3s→2×→Motion60/MP4→Undo cả hai
viewport và đối chứng nhóm hình học/asset/rate/codec/biên lệch.
Nguồn mở FFmpeg n7.1.6 [vf_subtitles.c](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/libavfilter/vf_subtitles.c#L200-L202),
[LGPL-2.1+](https://github.com/FFmpeg/FFmpeg/blob/n7.1.6/COPYING.LGPLv2.1)
chỉ đối chiếu ý nghĩa đồng hồ. Không khẳng định quay native,
hiệu năng, độ mượt cảm nhận, chất lượng ảnh hay riêng tư tổng quát.


### 30/12 · 0.5.167 preview: Shift+Space trên canvas chỉ đổi phát/dừng một lần

Trên ứng dụng Web đóng gói NSH .9, khi canvas thường đang có focus, Stage
đã xử lý Shift+Space nhưng canvas vẫn nhận kích hoạt mặc định. Một lần
nhấn có thể tạo hai chuyển trạng thái phát/dừng. Bản .166 thực tế ở hai
viewport và ba chế độ Source, Motion60, Draft30 tái hiện 24 cử chỉ ngắn/
giữ lặp từ đang phát hoặc đang dừng (và sáu cử chỉ chuyển focus khi giữ
phím). Chỉ bổ sung tổ hợp Shift+Space chính xác vào điều kiện captureKeys
hiện có trên canvas Web không chỉnh tâm Zoom. Giữ nguyên phím Space,
Stage, modifier khác, nút phát, Enter, chuột, vùng nhập text, Zoom và
native; không thêm shortcut toàn cục, không chỉnh lịch sử hay bộ dựng.

Bài kiểm tra riêng đi qua trình phát thật, chú ý keydown/up tin cậy,
repeat, focus và nút lân cận; không seek hay ghi dự án ngoài thao tác
đã yêu cầu. Giữ nguyên bài 0.5.157 trên dữ liệu webcam/mask và các
kiểm tra điều hướng. Đối chiếu marker hình vật lý, PTS hữu tỉ, PCM có dấu,
dữ liệu nguồn, bản xuất cũ và Undo trên fixture màn hình riêng; xem
MAINTENANCE để chạy và đối chiếu bản cũ. Không suy ra FPS, độ trễ,
hiệu năng, che nội dung hay xác minh native macOS.


### 30/12 · 0.5.168 preview: ghi rõ đồng hồ Source / Edited ngay tại ô Go

Ô nhập mốc trước đây dùng cùng tên “Go to time” và gợi ý định dạng
mm:ss.sss cho cả Source (thời gian gốc) và Draft 30/60 (thời gian đã
dựng), trong khi Seek và Range bên dưới luôn dùng thời gian gốc.
Với mẫu tổng hợp 4 s giữ [0,1) và [2,4), mốc 1.5 ở Source chỉ đến
ảnh vật lý 90, còn Draft chỉ đến ảnh 150; 3.5 hợp lệ ở Source nhưng
không hợp lệ trên Draft 3 s. Đây là điểm chưa rõ trong UX, không phải
lỗi thuật toán seek. Nhãn nhìn thấy cố định “Source time” / “Edited
time” và tên accessibility tương ứng dùng chính điều kiện rendered()
của đồng hồ hiện có. Giữ nguyên chiều rộng ô 104 px, thanh 47 px,
format, cảnh báo, chu kỳ focus/submit của host, input, seek, transport
và thao tác lưu; không đổi renderer, bridge, mask, hay dữ liệu.
Kiểm tra actual Web/Linux NSH 0.9 hai kích thước, đối chiếu mốc vật lý,
PTS và signed PCM độc lập. Không suy diễn native macOS, AT, tốc độ
phát hay tốc độ render.


### 30/12 · 0.5.169 preview: bảo vệ chữ phụ đề chưa áp dụng khi chuyển cue

Bản trước giữ chữ chưa áp dụng khi tua trong cùng cue, nhưng đổi cue
hoặc tạo cue mới vẫn nạp lại ô nhập ngay, như phạm vi .45/.49 đã ghi.
Mẫu tổng hợp thật trên NSH .9 Web/Linux ở 1280×780 và 1024×660 có 16
lần chuyển làm mất chữ đang soạn (hoặc ô đã xóa), 10 ca đối chứng
giữ nguyên. Bản mới chỉ hỏi Stay / Discard and switch trước thao tác
đổi cue của người dùng; giữ nguyên ý nghĩa chọn cue/seek cũ sau lựa
chọn Discard rõ ràng. Không tự lưu, không đổi renderer hoặc đồng hồ
Source/Draft. Nội dung tương đương sau trim, New chưa có chữ, và tua
cùng cue không hỏi. Giữ Add/Update/Delete, Undo, xác nhận SRT và
các hành vi xuất file cũ riêng biệt. Đáp án cũ không thể bỏ chữ thuộc
project/cue/range/ô nhập khác hoặc qua giai đoạn bận. Kiểm tra thực tế
hai kích thước và đối chiếu hình vật lý, PTS, glyph phụ đề và PCM
đã xuất độc lập; không khẳng định native macOS hay hiệu năng.


### 30/12 · 0.5.170 preview: giải thích trạng thái Speed của khoảng chọn

Trước đây nút Speed vẫn hoạt động đúng, nhưng khoảng chọn nhiều tốc độ
và tốc độ hợp lệ ngoài các nút preset đều không có nút đang chọn; một
khoảng nằm trong phần đã cắt chỉ làm các nút bị khóa. Nhãn mới trong
chính phần đệm của hàng Speed cho biết tốc độ đồng nhất, Mixed speeds,
No video in range hoặc Custom speed. Dùng cùng kết quả chọn khoảng
nguồn của editor, ưu tiên không có video kể cả khoảng rỗng; không đổi
thuật toán hay tốc độ gốc. Số hợp lệ ngoài preset không bị làm tròn
thành preset; số thập phân quá dài dùng nhãn ngắn và giữ giá trị đầy
đủ trong tên accessibility của nhóm không nhận focus. Không thêm
live region hay thao tác. Khi bận, nhãn vẫn mô tả khoảng chọn.
Kiểm tra Source và Motion60 trong app Web/Linux NSH .9 ở 1280×780
và 1000×660, khoảng nửa mở qua mép cắt, cùng tốc độ qua khoảng trống,
tốc độ trộn, điều khiển ngoài preset chỉ ở Source, phím chọn lại tốc độ,
Apply và Undo; đối chiếu khung hình vật lý, PTS và PCM đã xuất độc lập
trên mẫu tốc độ preset. Không thay đổi renderer, mask hay dữ liệu,
không khẳng định native macOS, AT, độ mượt hay hiệu năng.


### 30/12 · 0.5.171 preview: nhãn GIF luôn ghi rõ 15 fps, không âm thanh

Thanh trạng thái cũ đã giải thích GIF 15 fps · silent khi chưa có
biên nhận xuất. Sau khi lưu file, biên nhận thay chỗ dòng gợi ý đó;
nút GIF cũ chỉ có tên định dạng, ngay cả khi các lựa chọn MP4 đang
là HEVC/60 fps hoặc chất lượng khác. Nút mới hiện rõ GIF · 15 fps ·
silent và tên accessibility của thao tác. Không đổi chiều cao hàng
nút, hành vi disabled, thứ tự focus, kích thước/tỷ lệ xuất, payload
hay bộ dựng. Đây là mặc định của nút editor, không phải giới hạn
fps của bridge/CLI.

Kiểm tra Web/Linux NSH .9 hai kích thước, trước và sau biên nhận,
hai bộ lựa chọn MP4 và cả click/phím Enter. Giữ nguyên khung hình vật
lý, thời điểm đầu ra, PCM có dấu và file gốc/biên nhận cũ. Phép so
sánh lý tưởng floor của mẫu 60Hz giữ [0,1) và [2,4) vẫn không khớp
GIF15 (45/45 +1/+2 tick nguồn) và HEVC30 (38/90 +1); không sửa hoặc
gọi đó là pass lý tưởng. Tất cả nằm trong đoạn còn giữ, tăng đều,
clock và PCM/15fps GIF vòng đơn không âm thanh đối chiếu riêng.
Không khẳng định native macOS, AT, hiệu năng, độ mượt hay cadence
tổng quát.


### 30/12 · 0.5.172 preview: chọn đúng lưới hình của HEVC 30 fps trên đoạn dựng trần

Mẫu tổng hợp 0.5.171 giữ [0,1), [2,4) ở 1× khi xuất MP4 HEVC 30 fps
cho 38/90 hình lệch +1 tick nguồn. Mô hình AVTB microgiây khớp từng
slot đã giải mã trên bản tái tạo đúng hash, không chỉ số lượng lệch.
Khôi phục lưới thời gian 1/60 s sau cùng bước chọn hình/đổi đồng hồ
hiện có, trước fps=30; không đổi quy tắc làm tròn hay nguồn.
Chỉ một cổng riêng cho xuất tay HEVC30 Natural Balanced/High (không Draft), nhiều đoạn 1× gốc thật
sự rời nhau, mép 30 Hz và microgiây nguyên, offset lặp và chuỗi định
dạng đúng giá trị hữu tỷ, tối đa 24 giờ, H.264 MOV/MP4 thẳng, gốc 0,
nominal60. Khung không viền/đệm/bo/góc/tỷ lệ khác; không mask, zoom,
caption, camera, mic riêng, event hoặc track bỏ qua, không seek nguồn.
Không suy ra CFR từ fps trung bình: vẫn chiếu PTS thực của VFR lên 60 Hz
trước khi cắt. Giữ cổng H.264, webcam, GIF và các trường hợp ngoài
phạm vi; không sửa pha GIF 15 fps. Kiểm tra độc lập PTS, ID hình đã
chiếu, PCM có dấu, bản gốc/biên nhận và vùng mask mẫu ngoài cổng;
không khẳng định native, tốc độ, độ mượt cảm nhận hay che dữ liệu tổng quát.


### 30/12 · 0.5.173 preview: phân biệt mốc SRT tại xác nhận Replace

Tab Text đã nêu mốc nguồn và việc xuất áp dụng cắt/tốc độ.
Hộp Replace captions? trước đây chỉ báo thay toàn bộ phụ đề và
cảnh báo bỏ nội dung cue chưa áp dụng (nếu có). Giữ nguyên hai
cảnh báo và thêm ngữ cảnh tại đúng bước xác nhận: nhập SRT theo
Source time; tệp xuất Edited time đi với video dựng tương ứng.
Không thêm hộp thoại, không tự đoán/chuyển mốc, không cấm cue
nằm ngoài đoạn giữ. Cancel/Escape và Replace/Undo giữ hành vi cũ;
lần đầu không có phụ đề vẫn không qua hộp xác nhận này.

Mẫu Web/Linux NSH .9 giữ [2,6) tại 2×: cue nguồn [4.5,5.5)
xuất thành [1.25,1.75); nhập lại vào clip gốc vẫn là mốc nguồn
ngoài đoạn giữ, nên thao tác xuất SRT không có cue trả cảnh báo cũ.
Nhập có chủ ý cue nằm ngoài đoạn giữ cùng cue còn giữ, và nhập lên
chính video đã dựng 2 giây, vẫn có kết quả SRT như quy tắc hiện có.
Kiểm chứng cả hộp sạch/có chữ chưa áp dụng, nút/phím/AX thật,
mốc hình vật lý, PTS, PCM có dấu và tệp trước đó. Không thay đổi
bộ dựng hoặc pha lấy hình 2× trước đây, không khẳng định mất dữ liệu
của người dùng, native/macOS AT, tốc độ hay độ mượt.


### 31/12 · 0.5.174 preview: giữ bản nháp SRT khi chọn New recording

**Đã làm:** Dùng lại đúng xác nhận đang có của Projects khi chọn
New recording, sau khi lưu những thay đổi thật của dự án. Mốc .173
chỉ bảo vệ chữ cue chưa áp dụng ở đường này, chưa hỏi khi còn nội
dung SRT chưa import. Nếu có cả hai, giữ cảnh báo cue trước và nêu
rõ cả nội dung SRT. Stay/Escape giữ nguyên bản nháp, lựa chọn và
media; chỉ Discard and continue cho phép về giao diện quay. Không
tự nhập, cập nhật cue, lưu chữ chưa áp dụng, đọc thiết bị hay bắt
đầu quay. Giữ trường hợp sạch/khoảng trắng, lỗi lưu, luồng Projects,
Import/Replace và Quit như cũ. Không thay bộ dựng hoặc mask.

**Kiểm thử:** Bản gốc .173 chạy Web/Linux NSH 0.9 trên hai kích thước.
Bốn trường hợp SRT-only hoặc chữ SRT đến khi đang lưu tiêu đề đã
rời trình dựng không hỏi; sáu hộp thoại có cả SRT và cue không nhắc SRT.
Đối chứng chặn thao tác lặp trong lúc bận, giữ cue trống có chủ ý,
khoảng trắng, lỗi lưu được mô phỏng ở phản hồi dịch vụ; kiểm độc lập
ID hình/PTS và PCM của video lưu trước. Không khẳng định đã mất dữ
liệu người dùng, đóng cửa sổ native hoặc hiệu năng. Tiếp tục kiểm
thử native riêng khi có runner được phép.
