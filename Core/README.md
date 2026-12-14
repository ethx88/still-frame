# Timeline của Stillframe

`timeline.mjs` là mô-đun ESM thuần, dùng chung cho trình biên tập và tiến trình quản lý dự án. Từ thư mục gốc, chạy `node --test Core/*.test.mjs` để kiểm tra. Không cần cài thêm thư viện.

## Dữ liệu và mốc thời gian

- `createProject(eventsDoc, options)` khởi tạo dự án từ `{width, height, duration, events: [{t, x, y, kind}]}`. Tọa độ chuẩn hóa từ 0 đến 1, gốc ở góc trên trái. Chỉ sự kiện `click` kích hoạt zoom. Truyền `{autoZoom: false}` để tắt zoom tự động.
- `duration`, `segments`, `zooms` và `captions` luôn dùng **giây theo bản quay gốc**. Mỗi đoạn bao gồm điểm bắt đầu, không bao gồm điểm kết thúc. Ví dụ, `{start: 2, end: 6, rate: 2}` phát 4 giây gốc trong 2 giây thành phẩm.
- `validateProject(project)` trả lại đối tượng hợp lệ hoặc báo lỗi. Các đoạn phải theo thứ tự, không chồng lấn, tốc độ từ 0,125× đến 16×. Cần giữ ít nhất một đoạn. Các đường dẫn phải tương đối với thư mục dự án.
- `autoZooms` nhóm những lần nhấp gần nhau. Truyền `{segments: project.segments}` khi tạo lại zoom để bỏ qua nhấp chuột trong phần đã cắt. Mặc định zoom 1,75× từ 0,35 giây trước lần nhấp đầu đến 1,5 giây sau lần nhấp cuối, rút ngắn khi hai nhóm giao nhau. `zoomAt(project, t)` trả về tiêu điểm và độ phóng tại giây gốc `t`. Khi zoom thủ công chồng lấn, mục đầu tiên trong danh sách được ưu tiên.

## Chỉnh sửa

```js
import {createProject, createHistory, trim, cut, setSpeed, outputDuration} from './Core/timeline.mjs';

const history = createHistory(createProject({duration: 12, events: []}));
history.commit(trim, 1, 11);         // Giữ 10 giây
history.commit(cut, 3, 5);           // Còn 8 giây
history.commit(setSpeed, 6, 10, 2);  // Còn 6 giây khi phát
console.log(outputDuration(history.current)); // 6
history.undo();
history.redo();
```

`trim`, `cut`, `split` và `setSpeed` tạo bản chỉnh sửa mới, không thay đổi tệp gốc. Dùng `trimOutput`, `cutOutput` và `setOutputSpeed` nếu vùng chọn tính theo giây thành phẩm. `sourceToOutput` trả về `null` khi điểm gốc đã bị cắt. Ngược lại, tại ranh giới hai đoạn, `outputToSource` chọn đầu đoạn kế tiếp. Dùng `history.commit(project)` để ghi lại thay đổi về màu nền, webcam hoặc phụ đề. Lịch sử mặc định giữ tối đa 100 bước trong bộ nhớ, không ghi vào tệp.

## Vùng che và hiệu ứng (0.2)

Dự án cũ không có trường `masks` vẫn mở được. Dự án mới bắt đầu với `masks: []`. Mỗi vùng có `start`, `end` theo thời gian gốc và tọa độ `x, y, width, height` tính theo tỉ lệ khung hình gốc, trước khi zoom hoặc thêm nền. Góc trên trái là `(0, 0)`. Chiều rộng và chiều cao phải dương, toàn bộ hình chữ nhật phải nằm trong video. Mỗi dự án hỗ trợ tối đa 64 vùng.

```js
import {addMask, updateMask, removeMask, setStyle} from './Core/timeline.mjs';

history.commit(addMask, {
  start: 1.5, end: 4.5, kind: 'solid',
  x: 0.1, y: 0.2, width: 0.4, height: 0.15,
});
history.commit(updateMask, 0, {color: '#111827'});
history.commit(setStyle, {borderWidth: 4, shadow: true, effect: 'warm'});
// history.commit(removeMask, 0);
```

- `solid` che kín bằng màu đặc. `blur` làm mờ, `highlight` vẽ đường viền. `strength` từ 0 đến 1 (mặc định 0,7) chỉnh độ mờ hoặc độ dày đường viền, không làm trong suốt vùng màu đặc. **Với nội dung nhạy cảm, dùng màu đặc và xem lại video đã xuất**. Tệp gốc vẫn chứa thông tin chưa che.
- `masksAt(project, t)` trả về các vùng trên khung hình gốc. `draftMasksAt(project, t)` dùng giây thành phẩm, tính cả cắt, đổi tốc độ, zoom và phần bị cắt khỏi khung. Đây là tọa độ hướng dẫn, không phải mặt nạ điểm ảnh chính xác. Khi xuất, vùng màu đặc có thể rộng hơn vài điểm ảnh hoặc bắt đầu sớm hơn một phần khung hình để bảo vệ mép vùng.
- `setStyle` giữ nguyên các thuộc tính khác. Màu dùng `#RRGGBB`; đặt `backgroundGradient: null` để bỏ màu nền thứ hai. Độ dày viền video từ 0 đến 64 px, viền webcam từ 0 đến 32 px. Các hiệu ứng màu là `none`, `mono` và `warm`. Xem `DEFAULT_STYLE` trong `timeline.mjs` để kiểm tra giá trị mặc định cho webcam, âm thanh và con trỏ.

## Theo dõi vùng che (0.3)

`mask.tracking` là trường tùy chọn. Vùng che cũ không có trường này vẫn giữ vị trí cố định. Ví dụ dưới đây theo dõi một ô có chiều rộng bằng 20% và chiều cao bằng 10% khung hình gốc.

```js
const mask = {
  kind: 'solid', start: 1, end: 5, x: 0.1, y: 0.3, width: 0.2, height: 0.1,
  tracking: {
    keyframes: [
      {t: 1, x: 0.1, y: 0.3}, {t: 2, x: 0.2, y: 0.3},
      {t: 3, x: 0.6, y: 0.4}, {t: 5, x: 0.7, y: 0.5},
    ],
    lost: [{start: 2.2, end: 3}],
  },
};
```

- `maskPositionAt(mask, t)` trả về hình chữ nhật tại giây gốc `t`. Kích thước không đổi. Giữa hai mẫu hợp lệ, tọa độ thay đổi tuyến tính. Bên ngoài các mẫu nhưng vẫn trong cùng đoạn theo dõi, vị trí được giữ ở mẫu gần nhất. Có thể dùng mẫu tại `end` làm mốc cuối, nhưng vùng che chỉ hiện trước `end`.
- Trong khoảng mất dấu (`lost`), ngoài khoảng hoạt động hoặc khi một đoạn không có mẫu hợp lệ, hàm trả về `null`. Hệ thống không nội suy vượt qua đoạn mất dấu. Khi mất dấu, `solid` và `blur` chuyển sang màu đen phủ toàn bộ lớp màn hình, còn `highlight` tạm ẩn. Lớp webcam, âm thanh, phụ đề và tệp gốc không được che bằng cách này.
- `trackingWarnings(project, true)` chỉ báo các phần mất dấu còn lại sau khi cắt. Mỗi mục có `index` (vị trí vùng che tính từ 0), `kind`, `start` và `end` theo giây gốc. Bỏ đối số thứ hai để xem cả các đoạn đã cắt.
- Đổi vị trí, kích thước hoặc mốc thời gian của vùng bằng `updateMask` sẽ bỏ đường đi cũ. Đổi màu, loại vùng, cường độ, tốc độ phát hoặc cắt video không xóa đường đi. Truyền `{tracking: undefined}` để xóa riêng đường đi.
- Tối đa 8 vùng theo dõi và 18.001 mẫu cho mỗi dự án. Mỗi vùng theo dõi tối đa 99 giây, 6.000 mẫu tăng dần theo thời gian và 3.000 đoạn mất dấu không chồng nhau. Danh sách mẫu rỗng chỉ hợp lệ nếu đã đánh dấu mất dấu suốt vùng.

**Hãy kiểm tra bản xuất trước khi chia sẻ.** Trình theo dõi có thể bám nhầm mục tiêu mà không báo mất dấu. Để che dữ liệu nhạy cảm, ưu tiên vùng màu đặc có lề đủ rộng và kiểm tra cả những khung hình ngay trước và sau điểm cắt.
