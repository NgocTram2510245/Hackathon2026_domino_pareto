# Cài tiện ích TrustGate AI và chạy demo

## Cài trên Chrome

1. Nếu dùng bản ZIP, giải nén để được một thư mục có `manifest.json` ở ngay cấp thư mục gốc. Trong checkout, dùng thẳng thư mục `extension/`.
2. Mở `chrome://extensions`, bật **Developer mode**, chọn **Load unpacked** và trỏ đến thư mục chứa `manifest.json`.
3. Tiện ích xuất hiện với tên **TrustGate AI**. Ghim biểu tượng để mở popup từ trang cần kiểm tra.
4. Khởi động API ở `http://127.0.0.1:8000`. Popup dùng chỉ báo máy chủ. Web App và trang demo tĩnh được FastAPI phục vụ cùng cổng.

Trên Windows, chạy `run_demo.bat` để tạo venv, cài thư viện và bật registry mô phỏng. Hoặc chạy các lệnh dưới đây từ thư mục repo trong terminal Python/WSL.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.txt
TRUSTGATE_DATA_MODE=demo TRUSTGATE_ENABLE_MOCKS=0 HARNESS_ENABLED=1 \
  GEMINI_API_KEY= python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Trong terminal khác, cài dependency của cổng mô phỏng và chạy Vite.

```bash
cd university-payment-simulation
npm ci
npm run dev
```

Mở [cổng trường mô phỏng](http://demo-ute.localhost:5173/), nhập `SV001`, chọn **Tìm kiếm**, **VNPAY** rồi **Thanh toán**. Mở tiện ích và bấm **Quét trang này**. Xem **Hoạt động xác minh** ngay trong popup hoặc **Xem chi tiết trên Web App** để xem bước đã chạy, bằng chứng và khuyến nghị.

Mục **TrustGate AI đã phân tích được gì?** hiển thị ngay sau kết luận. Đọc thông tin nhận diện từ yêu cầu học phí, đích đọc từ QR và trạng thái đối chứng. Khi thiếu dữ kiện, từng dòng ghi **Chưa xác định**. Nguồn phân tích ghi **Gemini** hoặc **quy tắc cục bộ** dựa trên kết quả thực tế. Sau khi cập nhật thư mục tiện ích lên 0.2.1, bấm **Reload** trong `chrome://extensions` và quét lại trang.

Bản mới nhất là **0.3.0**, được đóng gói ở `dist/trustgate-ai-chrome-extension-0.3.0.zip`. Giải nén và nạp thư mục đó, hoặc reload bản nạp từ `extension/`. Cần khởi động lại backend để popup nhận metadata Gemini mới.

Để xác minh cấu hình Gemini thật trước khi demo, chạy từ thư mục gốc với môi trường Python đã cài dependency.

```bash
python -m eval.check_gemini_live --pipeline both
```

Kết quả phải có `extraction_source=llm` ở cả hai pipeline, `harness.ai_analysis=USED` và `harness.llm_calls=1` ở pipeline Harness. Script dùng dữ liệu tổng hợp và probe model một lần trước hai lượt kiểm tra. API key được lấy từ môi trường hoặc `backend/.env`.

## Kịch bản

| Kịch bản | Thao tác trong cổng mô phỏng | Bằng chứng cần quan sát |
| --- | --- | --- |
| A — Thanh toán đúng khoản | Chọn mặc định trên `demo-ute.localhost` và quét QR của SV001 | GREEN, tên trường và BIN/tài khoản mô phỏng khớp. |
| B — Đích nhận khác | Chọn **Tài khoản nhận thay đổi** | RED, tài khoản trong QR khác tài khoản hiển thị trên trang trường. |
| C — Thay đổi hành trình | Chọn **Thông tin đổi giữa các bước**. Trên trang học phí bật **Bắt đầu hành trình**, quét trang rồi tiếp tục qua gateway đến QR. | RED khi đối chiếu MSSV/hóa đơn đã thay đổi. Dùng **Xóa hành trình**, quét lại QR để xem kết quả của lượt quét độc lập. |
| D — Thiếu tên người nhận | Dùng QR ở kịch bản A | Fixture không nhúng tên. UI ghi nhận giới hạn về tên, còn bằng chứng đích nhận là cặp BIN/tài khoản. |
| E — Mã minh họa | Chọn **QR chỉ để minh họa** | YELLOW, QR bị loại khỏi đối chiếu đích học phí. |
| F — Đọc QR bằng vùng hiển thị | Chọn **QR trong khung ảnh được cô lập**. Bật tùy chọn tìm mã trong vùng hiển thị và đưa toàn bộ ảnh vào viewport. | Popup ghi nhận đã đọc mã bằng vùng hiển thị. |
| G — Lỗi Gemini | Chạy `python -m pytest tests/test_harness.py -k gemini_recovery -q` | Test double phát lỗi timeout, quota, auth và JSON/schema; request vẫn đi qua API thực và dùng trích xuất cục bộ. |

Để đối chiếu phiên bản, dừng API rồi đổi `HARNESS_ENABLED=0` trên cùng lệnh. Trình duyệt vẫn dùng luồng quét QR hiện hành, API dùng pipeline baseline và không có Agent Activity hoặc hành trình. Dùng `python -m eval.harness_comparison` để đo hai chế độ trên cùng bộ fixture.

## Kiểm thử và sử dụng với dữ liệu đối chứng chính thức

```bash
python -m pytest tests tests/contract/scan_http.py -q
TRUSTGATE_SIMULATION_URL=http://demo-ute.localhost:5173 node --test tests/qr-browser.cjs
```

Suite trình duyệt cần Chromium và `playwright-core` có sẵn. Xem thiết lập trong [tài liệu QR](../QR_ACQUISITION.md). `TRUSTGATE_DATA_MODE=official` chọn registry chính thức. Các QR trong cổng mô phỏng chỉ dùng với registry demo. Việc bật Gemini là tùy chọn; cấu hình key ở `backend/.env` hoặc trong môi trường.
