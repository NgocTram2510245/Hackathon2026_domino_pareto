# DEV 3 — Web App, Chrome Extension và trang demo

Phần giao diện của TrustGate AI. Web App và Extension dùng chung một API (`POST /api/scan`). Cả hai chỉ **hiển thị** kết luận của API, không tự quyết định RED/YELLOW/GREEN.

## 1. Chạy demo

```bat
run_demo.bat
```

- Server chạy tại `127.0.0.1:8000` với `TRUSTGATE_DATA_MODE=demo` và `TRUSTGATE_ENABLE_MOCKS=0`. Chỉ máy này truy cập được.
- Web App: <http://127.0.0.1:8000>
- Danh sách kịch bản: <http://127.0.0.1:8000/demo/>
- API docs: <http://127.0.0.1:8000/docs>

Nếu Gemini key nằm trong `backend\.env`, server sẽ dùng nó. Không có key thì dùng bộ trích xuất dự phòng (regex), kết quả 4 kịch bản không đổi.

## 2. Bốn kịch bản demo

Tên miền `*.localhost` luôn trỏ về máy đang chạy, nên mỗi kịch bản có "tên miền" riêng mà không phải cấu hình gì.

| # | Mở trang | Kỳ vọng | Ý nghĩa |
|---|---|---|---|
| 1 | `http://school.localhost:8000/demo/valid.html` | GREEN | Trang chính thức, QR đúng tài khoản 000DEMOA |
| 2 | `http://impostor.localhost:8000/demo/fake-domain.html` | RED: `PAGE_DOMAIN` | Tên miền mạo danh đã được ghi nhận, thúc giục chuyển tiền |
| 3 | `http://school.localhost:8000/demo/qr-mismatch.html` | RED: `QR_ACCOUNT_MISMATCH` | **WOW**: trang và giao diện đúng, số tiền đúng, nhưng QR bị tráo sang 000DEMOB |
| 4 | `http://unknown.localhost:8000/demo/unknown.html` | YELLOW | Đơn vị thu hộ không có trong danh mục, cần xác minh thêm |

Web App có 4 nút "Chạy thử kịch bản demo" với đúng nội dung này, dùng khi không có Extension.

## 3. Cài Extension (Chrome hoặc Edge)

1. Mở `chrome://extensions` và bật **Developer mode**.
2. Bấm **Load unpacked**, chọn thư mục `extension/` của repo.
3. Ghim biểu tượng TrustGate lên thanh công cụ.
4. Mở một trang demo, bấm biểu tượng rồi bấm **Quét trang này**.
5. Bấm **Xem chi tiết trên Web App** để mở bản đầy đủ. Dữ liệu được chuyển qua phần `#scan=` của URL, phần này trình duyệt không gửi lên server. Web App xóa nó ngay sau khi đọc.

**Quyền:** `activeTab` và `scripting`. `host_permissions` chỉ gồm `http://127.0.0.1:8000/*`. Extension chỉ quét khi người dùng bấm nút.

**ID cố định:** `manifest.json` có trường `key` (khóa công khai) nên mọi máy cài *Load unpacked* đều ra cùng ID `cldiglkommcdeedljhpenjfkhhmfonpi`. `run_demo.bat` đưa `chrome-extension://<ID>` vào `TRUSTGATE_ALLOWED_ORIGINS` của server, phòng khi Chrome kiểm tra CORS với trang popup. Nếu bạn chạy server theo cách khác, thêm origin này vào biến môi trường đó. Đổi `key` thì phải đổi ID ở `run_demo.bat` (test `tests/test_demo_pages.py` sẽ báo nếu hai nơi lệch nhau).

**Extension đọc gì:**
- URL trang, đã bỏ phần `#...`.
- Chữ đang hiển thị trong `main`/`article`. Bỏ qua menu, header, footer, sidebar, nút bấm, ô nhập, phần bị ẩn, và toàn bộ form đăng nhập/OTP. Tối đa 10.000 ký tự, mỗi đoạn cách nhau một dòng trống.
- Ảnh chụp vùng đang thấy của tab (`captureVisibleTab`). Extension cắt riêng mã QR (thêm 16px viền trắng), thu nhỏ còn tối đa 1600px.
- Không đọc giá trị ô nhập, mật khẩu, OTP, cookie hay storage.

**Khi không tự nhận ra QR:** bấm "Chọn ảnh QR" ở cuối popup. Nếu popup tự đóng khi mở hộp chọn file, tải ảnh trên Web App.

## 4. Web App

- `frontend/index.html`, `style.css`, `app.js`: HTML/CSS/JS thuần, không dùng CDN, chạy được khi không có mạng.
- Nhập URL, nội dung và ảnh QR: chọn file, kéo thả hoặc dán (Ctrl+V). Ảnh vượt giới hạn API (3 MiB, 8 triệu điểm ảnh, 8192px mỗi cạnh) được tự thu nhỏ.
- Kết quả gồm:
  - banner kết luận và khuyến nghị;
  - **4 lớp kiểm tra** (Tên miền, Trích xuất ngữ cảnh AI, Phân tích QR, Đối chứng bằng chứng), tổng hợp từ `checks[]`;
  - bảng **Trang web | Mã QR | Nguồn đối chứng**;
  - danh sách check kèm chip bằng chứng (bấm chip để nhảy tới bằng chứng);
  - danh sách bằng chứng;
  - JSON gốc.
- Xử lý lỗi: mất kết nối, quá 25 giây, 422 (dữ liệu sai hoặc ảnh không đọc được), 5xx.
- Mọi dữ liệu từ API và người dùng đều hiển thị bằng `textContent`, không dùng `innerHTML`.

## 5. Kiểm thử

```bat
.venv\Scripts\python -m pytest -q
```

- `tests/test_demo_pages.py` đọc từng trang demo giống Extension (chỉ phần `main`) rồi gọi API thật. Kỳ vọng lần lượt GREEN, RED, RED, YELLOW. File này cũng kiểm tra trang demo không có form/ô nhập và `/docs` không còn endpoint của starter.
- Đã kiểm tra trên trình duyệt tích hợp:
  - 4 nút demo của Web App;
  - chạy `extractor.js` thật trên 4 trang `*.localhost:8000`;
  - popup chạy với `chrome.*` giả lập: cắt QR ở zoom 100% và 200%, không có QR, trang `chrome://`, máy chủ tắt;
  - chuyển kết quả sang Web App;
  - các trạng thái lỗi;
  - bố cục trên điện thoại.

**Checklist Tú cần tự làm trên Chrome thật** (công cụ của Claude không cài được extension):

- [ ] Load unpacked thư mục `extension/` thành công, không báo lỗi.
- [ ] Quét đủ 4 trang demo và ra đúng 4 kết quả ở bảng trên.
- [ ] Thử ở zoom 125% và 150% (Ctrl + +): vẫn tự cắt được QR.
- [ ] Bấm "Xem chi tiết trên Web App": Web App mở và ra cùng kết quả.
- [ ] Tắt server rồi quét: popup báo "Chưa kết nối được máy chủ TrustGate".

## 6. Giới hạn đã biết

- QR động (`DEMO-UTE`, MSSV trong mã tham chiếu) đã được Trâm nối vào API (commit `60881fa`) và chạy ở chế độ demo. API **che** MSSV, mã hóa đơn, mã tham chiếu và nội dung chuyển khoản (`[đã ẩn]`) sau khi so khớp, nên Web App chỉ ghi "Đã ẩn" cùng kết quả khớp/không khớp. Chưa có nút demo cho QR động. Muốn thử: dán nội dung trong `demo/dynamic/SV001.json` và chọn ảnh `demo/assets/dynamic/SV001.png`; ảnh `other-student.png` ra RED.
- Chạy ở `TRUSTGATE_DATA_MODE=official` thì các trang demo ra YELLOW. Đây là đúng thiết kế: danh mục chính thức không có `*.localhost`.
- Popup của Chrome tự đóng khi mất focus. Nếu lỡ đóng giữa chừng, mở lại và quét lại.
