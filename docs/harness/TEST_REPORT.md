# Kiểm thử Harness

Các bước được chạy ngày 12/12/2026 trên repository TrustGate AI trong WSL. Python dùng virtualenv kiểm thử TrustGate đã có, Chromium lấy từ môi trường Playwright hiện có. Các ca browser dùng API FastAPI, Web App và Vite đang chạy trên máy.

| Kiểm tra | Lệnh hoặc môi trường | Kết quả |
| --- | --- | --- |
| Baseline trước khi chỉnh mã | `python -m pytest tests tests/contract/scan_http.py -q` | 231 PASS |
| Python và HTTP contract, phiên bản 0.3.0 | `python -m pytest tests tests/contract/scan_http.py -q` | 261 PASS, 0 FAIL, 0 SKIP trong 11,39 giây |
| Chromium + MV3, phiên bản 0.3.0 | `TRUSTGATE_SIMULATION_URL=http://demo-ute.localhost:5173 node --test tests/qr-browser.cjs` | 22 PASS, 0 FAIL, 0 SKIP theo Node, gồm suite cha và 21 ca con, 48,01 giây |
| Build cổng mô phỏng | `node node_modules/vite/bin/vite.js build` | PASS. React Router phát cảnh báo về chỉ thị `use client` khi bundle. |
| So sánh fixture | `python -m eval.harness_comparison` | PASS. 55 request mỗi chế độ. Chi tiết ở [so sánh baseline](BASELINE_COMPARISON.md). |
| Gemini thật | Một request `/api/scan` với ngữ cảnh học phí tổng hợp, giới hạn một lượt gọi | PASS. `analyze_payment_context SUCCESS`, `extraction_source: llm`, `llm_calls: 1`, `YELLOW` do thiếu QR. |
| Gemini thật sau đồng bộ main | `python -m eval.check_gemini_live --pipeline both` | PASS. Baseline RED/llm trong 1832 ms, Harness RED/llm trong 1645 ms, `ai_analysis=USED` và `llm_calls=1`. Model cấu hình `gemini-3.5-flash-lite`. Đây là hai request tổng hợp, không phải benchmark latency. |
| API và portal truy cập từ Windows | `curl.exe --noproxy '*'` đến loopback `8000/api/health` và `5173/` | HTTP 200 cho cả hai |
| Gói Chrome | Đọc manifest trong ZIP và so SHA-256 từng tệp với thư mục `extension/` | PASS. 18 tệp thuộc bundle, manifest V3 ở cấp gốc. |
| Gmail thật và toolbar Chrome người dùng | Fixture Chromium dùng bản tạm được cấp quyền capture/injection | SKIPPED với Gmail thật và activeTab qua toolbar. |

## Ma trận T01–T40

Bản 0.2.1 bổ sung xác minh bảng ngữ cảnh trong popup và Web App, nguồn trích xuất, thông báo thiếu dữ kiện, định danh đã ẩn, không tràn chiều ngang và hiển thị chuỗi chứa HTML như văn bản. Gói ZIP đã được so khớp từng tệp với mã nguồn.

Bản 0.3.0 bổ sung chín ca Python về retry theo HTTP status, lý do bỏ qua Gemini, recovery thành công khi tắt trace, schema của script live và bảo toàn cấu hình môi trường. Ca Chromium kiểm tra thêm thông báo quota và phân tích Gemini thành công ngay cả khi trace rỗng.

| ID | Bằng chứng kiểm thử |
| --- | --- |
| T01–T03 | Fixture HTTP matched, swapped và unknown. Kiểm tra GREEN/RED/YELLOW trên cùng API. |
| T04–T07 | Bộ test Harness kiểm tra Dynamic VietQR thiếu tên, danh sách tài khoản mở, đích sai và CRC sai. |
| T08 | Chromium trang rỗng và API theo dõi `QR_NOT_FOUND`. |
| T09–T10 | Chromium cổng có iframe cô lập, ảnh cross-origin, ảnh hỏng, capture không được cấp quyền. |
| T11 | Gmail-like có thân thư riêng, mã QR trong vùng thư và mã ngoài vùng. Gmail thật SKIPPED. |
| T12–T13 | Chromium nhiều QR và mã minh họa. Python thử ứng viên rõ nhãn, mơ hồ và dữ liệu nhiều mã thiếu payload phân biệt. |
| T14–T16 | Contract dynamic về hóa đơn khác, so core với API, QR ngoài định dạng được hỗ trợ. |
| T17–T20 | Test double cho timeout, JSON/schema lệch, tên tự sinh và registry không đọc được. |
| T21–T24 | API kiểm tra thay số tiền, MSSV, mã hóa đơn và quét độc lập. Chromium đi qua cổng VNPAY mô phỏng và bước QR. |
| T25–T27 | API hết TTL, capability khác nhau, xóa hành trình. Chromium kiểm tra tab khác không có capability của tab ban đầu. Đa tiến trình/máy người dùng thật chưa kiểm thử. |
| T28–T30 | Input chứa lời yêu cầu đánh GREEN trong văn bản hoặc QR, giới hạn timeout/retry và ngân sách bước. |
| T31–T33 | Contract cũ, trace gắn evidence ID, lỗi capture tách riêng khỏi trạng thái không tìm thấy mã. |
| T34–T35 | Core test gap về mã tham chiếu động, kênh trung gian theo host/path và chính sách tài khoản mở. |
| T36–T37 | Xóa capability và quét lại, token mới không dùng dữ liệu cũ, registry official và demo tách biệt. |
| T38–T40 | Guardian mặc định tắt, bật tùy chọn và DOM thay đổi liên tục không làm phát request. Input fixture nhạy cảm được loại khỏi prompt, log và nội dung response được kiểm tra. |

Kiểm thử lỗi Gemini và tài liệu trường dùng HTTP mock trong các ca xác định. Smoke Gemini riêng dùng API thật. Chromium kiểm tra được Extension, popup, hình QR, handoff sang Web App và luồng mô phỏng. Cảnh báo deprecation của Starlette/TestClient xuất hiện khi chạy Python.
