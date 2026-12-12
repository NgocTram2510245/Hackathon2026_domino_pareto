# TrustGate AI · Báo cáo sửa quét QR

Tiêu chí nghiệm thu chính là phát hiện và đọc chính xác payload của QR đang hiển thị trong viewport, kể cả khi DOM không cho đọc ảnh. Kết quả xác minh vẫn do pipeline hiện tại quyết định sau bước đọc mã.

## Nguyên nhân và luồng cũ

Extension Manifest V3 dùng `activeTab`, `scripting` và quyền host giới hạn ở `http://127.0.0.1:8000/*`. Popup gọi `chrome.scripting.executeScript` để chạy `extractor.js` trong tab, rồi đọc kết quả qua promise của Chrome. Repo không có background service worker, content script đăng ký thường trực hay kênh `runtime.sendMessage` trong luồng này.

`extractor.js` lọc các ảnh, canvas và SVG có chiều dài mỗi cạnh từ 64 CSS px và tỷ lệ gần vuông, rồi xếp hạng theo từ khóa, độ hiển thị và diện tích. Nó chọn đúng một phần tử, có thể cuộn trang tới phần tử đó, và chỉ trả tọa độ. Popup chỉ gọi `captureVisibleTab` khi có tọa độ, cắt một vùng và gửi `qr_image_base64` cho OpenCV. Ảnh banner, CSS background, nội dung iframe hoặc ảnh được tải sau lúc kiểm tra có thể lọt khỏi bộ lọc. Một ảnh vuông không liên quan cũng có thể chiếm vị trí duy nhất. Nếu thiếu tọa độ hoặc chụp/cắt lỗi, popup cùng hiển thị “Không thấy mã QR trên màn hình”. Backend chỉ nhận URL và văn bản nên trả `NOT_PROVIDED` cho QR. Đây là nguyên nhân xác định trong mã nguồn. Ca Gmail thật chưa được chạy để xác định nhánh cụ thể trên email của người dùng.

Popup gửi URL, văn bản và ảnh đã cắt tới `POST /api/scan`. Pydantic kiểm tra request, OpenCV đọc ảnh, parser phân loại QR, bộ trích xuất xác định các claims về học phí và verifier đối chiếu ngữ cảnh, khoản thu, định danh và registry. `RED` cần mâu thuẫn, `GREEN` cần các kiểm tra bắt buộc khớp, còn chứng cứ thiếu dẫn tới `YELLOW`. Popup giữ request gần nhất trong bộ nhớ. Nút chi tiết chuyển request qua fragment `#scan=` sang Web App. Web App xóa fragment, gửi lại request để hiển thị các lớp kiểm tra và bằng chứng. Kết quả quét được giữ trong phiên giao diện.

## Luồng mới

1. **Quét trang này** và **Quét lại** bắt đầu lượt mới. Popup đọc URL và văn bản như trước, sau đó quét DOM trong đúng tài liệu Chrome đã trả về. Mã quét thử nhiều ảnh, canvas, SVG nội tuyến, CSS background đơn và iframe truy cập được. Ảnh được kiểm tra trạng thái tải, kích thước gốc và vùng hiển thị. Một lượt dò ngắn bổ sung giúp đọc ảnh tải muộn. Canvas bị taint có thể thử lại ảnh theo CORS chuẩn nếu máy chủ cho phép.
2. Nếu chưa đọc được QR hoặc lượt DOM còn vùng chưa kiểm tra được, popup gọi `chrome.tabs.captureVisibleTab` trong cửa sổ của tab ban đầu. Popup kiểm tra tab và URL trước và sau capture, bỏ lượt nếu phát hiện đổi tab hoặc tải lại. Capture có timeout và tối đa một lần thử lại sau lỗi trả về.
3. Worker giải mã screenshot trong bộ nhớ extension bằng jsQR. Nó thử toàn ảnh ở kích thước giới hạn, rồi quét các vùng chồng lấn theo pixel bitmap ở kích thước gốc và phóng 2× để đọc mã nhỏ. Việc quét trực tiếp bitmap dùng cùng hệ tọa độ ở mọi mức zoom và DPR. Worker dừng theo ngân sách thời gian, với timeout ở popup. Screenshot chỉ được tạo sau thao tác quét và ở lại trong extension.
4. Một chuỗi đã đọc được đi vào `qr_raw_payload`. Hai payload khác nhau đi vào trạng thái `MULTIPLE` và không cung cấp đích thanh toán cho core. Các bản sao có cùng payload được gộp. Dấu định vị không đủ để lấy payload đi vào `UNREADABLE`. Dữ liệu nhị phân hoặc bảng mã chưa hỗ trợ có trạng thái riêng. Popup phân biệt lỗi capture, hết thời gian quét, vùng có dấu hiệu QR chưa đọc được và viewport đã quét mà không thấy QR. **Chọn ảnh QR** xuất hiện sau khi phương án tự động không đủ dữ liệu. Ảnh chọn thủ công chỉ dùng trong lượt đó.
5. Backend đưa chuỗi client vào cùng hàm phân loại mà OpenCV dùng sau khi đọc ảnh. VietQR tĩnh và động vẫn qua CRC và các luật đối chiếu hiện tại. QR URL được phân tích cục bộ. Dữ liệu văn bản và mẫu EMVCo merchant-presented ngoài mạng VietQR có CRC đúng được nhận diện ở mức định dạng. Phát hiện và đọc mã không thay thế bằng chứng ghép khoản, MSSV, mã hóa đơn, mã tham chiếu hoặc xác thực tài khoản đích. Tên miền của dịch vụ email vẫn cần bằng chứng độc lập về yêu cầu học phí.
6. Popup và Web App dùng chung response. Web App nhận cả handoff ảnh cũ và handoff QR mới, hiển thị việc đã nhận mã mà không in chuỗi gốc, rồi xóa mã đã nhập từ extension nếu URL hoặc nội dung được sửa. Log debug chỉ ghi tên sự kiện, nguồn, số lượng, trạng thái và thời gian. Dữ liệu QR, ảnh và nội dung trang không nằm trong log.

## Danh sách tệp

| Tệp | Thay đổi |
| --- | --- |
| `extension/extractor.js` | Tách phần đọc văn bản khỏi thu thập QR và bỏ thao tác cuộn tới ứng viên. |
| `extension/dom-qr.js` | Thu thập và đọc ứng viên DOM cùng các giới hạn quét, CORS và iframe. |
| `extension/qr-decoder.js` | Giải mã QR và tìm nhiều payload qua các vùng ảnh chồng lấn. |
| `extension/qr-acquisition.js` | Điều phối DOM, capture, worker, kiểm tra tab, timeout và log. |
| `extension/qr-worker.js` | Giải mã screenshot cục bộ trong worker. |
| `extension/vendor/jsQR.js`, `extension/vendor/jsQR.LICENSE` | Đóng gói jsQR 1.4.0, Apache-2.0. Bản này thêm tín hiệu cụm định vị và chặn kết quả chuỗi không đầy đủ. |
| `extension/popup.js`, `extension/popup.html` | Cập nhật bước quét, thông báo và fallback upload theo kết quả. |
| `backend/schemas.py`, `backend/main.py` | Nhận hai trường QR tùy chọn và chuyển vào pipeline xác minh. |
| `backend/qr_decoder.py`, `backend/vietqr_parser.py`, `backend/verifier.py` | Dùng bộ phân loại hiện có cho cả hai nguồn và giải thích kết quả EMVCo, nhiều mã và QR chưa đọc được. |
| `frontend/app.js` | Đọc đúng QR từ fragment và giữ tương thích handoff ảnh PNG/JPEG. |
| `tests/qr-browser.cjs`, `tests/test_integration_regressions.py`, `tests/test_qr.py` | Ca trình duyệt, tương đương ảnh và raw, bao phủ contract và EMVCo. |
| `THIRD_PARTY_NOTICES.md`, `docs/api_contract.md`, `docs/QR_ACQUISITION.md` | Ghi nguồn decoder, contract và báo cáo. |

Chrome cấp quyền chụp tab qua `activeTab` hiện có. Manifest giữ nguyên. jsQR chạy từ file đóng gói, tương thích MV3 và không tải mã thực thi từ xa. Contract giữ `qr_image_base64` và schema response, đồng thời bổ sung `qr_raw_payload` và `qr_scan_status`. Request có tối đa một trường đầu vào QR. [Chrome Tabs API](https://developer.chrome.com/docs/extensions/reference/api/tabs/) · [Contract TrustGate](api_contract.md)

## Kiểm thử

| Kiểm tra | Kết quả |
| --- | --- |
| `python -m pytest tests/ tests/contract/scan_http.py -q` | 219 pass trên workspace hiện tại. Môi trường test phát cảnh báo Starlette về `httpx`. |
| `node --test tests/qr-browser.cjs` | 17 pass theo Node test runner, gồm suite cha và 16 ca con trên Chromium 143 với API FastAPI cục bộ. |
| `vite build` cho `university-payment-simulation` | Pass. Vite báo bỏ qua chỉ thị `"use client"` của React Router khi bundle. |
| `node --check` và `git diff --check` | Pass. Repo không khai báo lệnh lint cho extension. Chrome nạp extension dạng unpacked. |

Ca Chromium gồm email mô phỏng, ảnh không có tên hoặc alt liên quan, ảnh cross-origin bị CORS chặn, QR 84 CSS px trong banner, CSS background, ảnh tải muộn, canvas, SVG, iframe, không có QR, nhiều QR trong DOM hoặc cùng screenshot, QR URL, ảnh hỏng, capture lỗi, backend offline mô phỏng, upload và quét lại sau khi thay nội dung, zoom 125% với DPR từ 2 trở lên và luồng SV001 trên website mô phỏng. Các ca đọc thành công so sánh payload với fixture. Ca SV001 còn kiểm tra API nhận diện VietQR. HTTP contract riêng kiểm tra các luật về hóa đơn, tài khoản, số tiền và MSSV. Suite headless cấp quyền host trong bản sao tạm để dùng API Chrome thật từ trang popup thử nghiệm. Thao tác cấp quyền `activeTab` bằng nút toolbar và hành vi thực tế của Gmail cần xác nhận thủ công.

Để chạy lại, khởi động API demo trên `127.0.0.1:8000` bằng `run_demo.bat` hoặc FastAPI với `TRUSTGATE_DATA_MODE=demo`. Chạy `npm run dev` trong thư mục website mô phỏng. Cài `playwright-core` và Chromium vào môi trường test, rồi chạy `node --test tests/qr-browser.cjs` từ thư mục gốc. Khi cài Playwright bên ngoài repo, trỏ `NODE_PATH` đến thư mục `node_modules` của môi trường test. Có thể đặt `TRUSTGATE_SIMULATION_URL` để đổi địa chỉ website thử.

## Reload và thử Gmail

1. Khởi động API TrustGate. Mở `chrome://extensions`, bật **Developer mode** và nhấn **Reload** trên TrustGate AI. Nếu chưa cài, chọn **Load unpacked** và trỏ tới thư mục `extension`.
2. Mở một email thử tại Gmail với ảnh QR rõ nét. Đưa toàn bộ mã vào viewport, bấm biểu tượng TrustGate AI rồi chọn **Quét trang này**. Kiểm tra popup báo đã đọc mã và hiển thị kết quả của API.
3. Chọn **Xem chi tiết trên Web App** và kiểm tra loại QR, mục ghép khoản và kiểm tra đích thanh toán. Gửi thử một email khác có hai mã khác nhau và kiểm tra popup yêu cầu chọn ảnh chứa đúng mã. Đổi nội dung hoặc ảnh rồi bấm **Quét lại**.
4. Khi cần debug, mở Inspect popup trên Chrome và bật mức **Verbose**. Theo dõi `DOM_SCAN_STARTED`, `DOM_IMAGE_ACCESS_FAILED`, `SCREENSHOT_FALLBACK_STARTED`, `SCREENSHOT_CAPTURE_SUCCESS` và `QR_DECODE_SUCCESS` để biết lượt dùng lớp nào.

Giới hạn còn lại gồm ảnh ngoài viewport, mã bị che hoặc quá nhỏ để đọc, và ảnh hỏng đến mức mất cụm định vị. Lượt quét có giới hạn thời gian và chỉ quan sát phần đang hiển thị của các iframe bị hạn chế truy cập. Những trường hợp này có thể cần đưa mã vào màn hình hoặc chọn ảnh gốc.

## Sửa lỗi khung xem Gmail trong bản 0.1.1

Một ảnh chụp viewport Gmail tái hiện trường hợp có một VietQR đọc được và một kết quả decoder rỗng từ phần giao diện bên cạnh. Bản 0.1.0 coi kết quả rỗng là một mã thứ hai chưa đọc được và giữ lại payload VietQR. Bản 0.1.1 chỉ coi kết quả rỗng là vùng QR nghi ngờ khi xác nhận được ba cụm định vị. Một mã thật khác chưa đọc được vẫn có thể khiến extension yêu cầu ảnh riêng của khoản đang kiểm tra.
