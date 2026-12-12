# TrustGate · Contract tích hợp Dev 1 và Dev 2

**Đã chốt cho MVP ngày 12/12/2026.** Web App và Extension dùng chung `POST /api/scan`. Dev 1 sở hữu HTTP, `ScanRequest`, `ScanResponse`, trích xuất và ghép khoản. Dev 2 sở hữu bộ giải mã, registry, luật xác minh và bằng chứng.

Client gọi `/api/scan` để xác minh thực tế. Các fixture giao diện qua query `mock` chỉ bật khi server đặt `TRUSTGATE_ENABLE_MOCKS=1`. Đặt `TRUSTGATE_DATA_MODE=demo` để chạy bộ dữ liệu demo qua chính pipeline thực tế.

Chế độ `demo` bật VietQR động với dữ liệu tổng hợp. Chế độ `official` bật khi server đặt `TRUSTGATE_ENABLE_DYNAMIC_QR=1`. Khi tính năng tắt, QR động hợp lệ trả `qr.status=UNSUPPORTED` và `qr.reason=DYNAMIC_DISABLED`. API vẫn nhận các request cũ.

## Request và lỗi ảnh

Gửi JSON với `source` là `web` hoặc `extension` và ít nhất một đầu vào. Có thể gửi `url`, `page_text` và tối đa một trong ba trường QR:

- `qr_image_base64` dùng cho ảnh PNG/JPEG đã chọn. Backend giải mã ảnh như trước.
- `qr_raw_payload` chứa chuỗi nguyên văn đọc được từ một mã QR, tối đa 7.089 ký tự. Backend tự phân loại chuỗi và đối chiếu bằng luật hiện hành. Trạng thái đọc thành công không xác thực nguồn ảnh, yêu cầu đóng học phí hay đích đến.
- `qr_scan_status` nhận `MULTIPLE`, `UNREADABLE` hoặc `UNSUPPORTED` nếu client có kết quả quét nhưng không gửi được một chuỗi an toàn để đối chiếu. Các giá trị ánh xạ lần lượt thành `SELECT_ONE_QR`, `NO_READABLE_QR` và `UNSUPPORTED_FORMAT` trong `qr.reason`.

Ví dụ tra tên miền:

```json
{"source":"web","url":"http://school.localhost/tuition","page_text":null,"qr_image_base64":null}
```

| Đầu vào | HTTP | Kết quả |
|---|---|---|
| Request rỗng, base64 hỏng, sai loại ảnh hoặc vượt giới hạn | 422 | Lỗi validation. Dev 1 cũng ánh xạ `INVALID_IMAGE` từ decoder sang 422. |
| Có URL hoặc văn bản, thiếu cả ba trường QR | 200 | `qr.status=NOT_PROVIDED` |
| PNG/JPEG hợp lệ nhưng mờ hoặc có nhiều mã | 200 | `UNREADABLE`; nhiều mã trả `reason=SELECT_ONE_QR` |
| Đọc được mã nhưng CRC sai hoặc định dạng ngoài phạm vi | 200 | `UNSUPPORTED`; CRC sai có `crc_valid=false`, dữ liệu đích chuyển tiền để `null` |
| Đọc được EMVCo có CRC đúng, thuộc mạng ngoài VietQR | 200 | `UNSUPPORTED` với `qr.reason=UNSUPPORTED_EMVCO` |
| Đọc được VietQR hoặc URL | 200 | `DECODED`. VietQR giữ account và BIN dạng chuỗi. QR URL giữ `qr.url` để kiểm tra cục bộ. |

Decoder nhận bytes PNG/JPEG, base64 chuẩn, data URI hoặc `None`. Ảnh tối đa 3 MiB, 8 triệu pixel, 8.192 pixel mỗi chiều. Nếu Dev 1 đã chuyển base64 thành bytes để kiểm tra request, truyền trực tiếp bytes vào `verify_payment`.

Gửi URL của trang web qua `url`. Có thể kiểm tra chỉ với URL. Backend đối chiếu hostname thực và đường dẫn đối tác với registry cục bộ. Tên miền đã có bằng chứng mạo danh còn hiệu lực trả `RED` và `PAGE_DOMAIN=MISMATCH`, kể cả khi thiếu văn bản hoặc QR. Nếu tên của kênh đã xác minh xuất hiện bên trong một hostname khác, `PAGE_URL_LOOKALIKE=UNKNOWN` nêu dấu hiệu và kết luận là `YELLOW` khi các kiểm tra khác chưa có mâu thuẫn độc lập. Trang có domain hợp lệ mà chỉ gửi URL trả `PAGE_DOMAIN=PASS` và tổng thể `YELLOW`. Kho demo có dữ liệu mạo danh tổng hợp. Kho chính thức dùng các bản ghi đã xác minh trong registry hiện có. Backend phân tích URL cục bộ.

## Bàn giao dữ liệu trong backend

1. Dev 1 truyền URL thực của trang trong `domain.url`, hostname và trạng thái `MATCH | UNKNOWN | MISMATCH`. `MATCH` ánh xạ thành `PAGE_DOMAIN=PASS`. Kênh đối tác phải khớp cả hostname và đường dẫn đã xác minh. Domain lạ hoặc giống tên trường trả `UNKNOWN`.
2. `guarded_extracted` dùng ID từ registry (hiện có `DEMO`, `HCMUT`, `HCMUTE`), `action=PAY_TUITION`, `purpose=TUITION` và `method=VIETQR | BANK_TRANSFER | PAYMENT_URL`; core cũng nhận alias `URL`. `amount` là số nguyên VND, `account` và `bank_bin` là chuỗi giữ nguyên số 0 đầu. Giá trị thiếu hoặc mơ hồ để `null`. Mỗi claim dùng đối chiếu có `evidence_quotes` nguyên văn và Dev 1 kiểm tra quote hỗ trợ đúng giá trị.
3. Server xác định ghép khoản từ hướng dẫn thanh toán gắn với QR trong cùng chỉ dẫn rõ ràng hoặc mã hóa đơn/tham chiếu ở hai nguồn khớp. Với VietQR động thiếu cặp mã hóa đơn/tham chiếu, MSSV có quy tắc registry và số tiền cùng khớp có thể xác nhận một khoản đã được nhận diện. Quy tắc này chỉ dùng khi ngữ cảnh đủ rõ. Dấu hiệu QR minh họa, QR của sinh viên/hóa đơn/biểu mẫu khác, hoặc có nhiều lựa chọn chưa phân biệt được giữ `PAYMENT_CONTEXT=UNKNOWN`. Nếu mã hóa đơn khớp và MSSV lệch, bộ xác minh ghi nhận lệch MSSV. Server chọn registry bằng `TRUSTGATE_DATA_MODE=official|demo`.
4. Bản ghi trường gồm `id`, `name`, `aliases`, `official_domains`, `payment_channels`, `verified_accounts`, `account_policy` và `evidence`. Nguồn đối chứng có ID, phạm vi, URL nguồn, ngày xác minh, hạn nếu có và nhãn `synthetic`. Trường chưa có trong registry vẫn cho phép so một claim trên trang với QR đã ghép đúng khoản.

```python
from backend.verification import verify_payment

result = verify_payment(domain, guarded_extracted, image, same_payment_request=paired)
result["extraction_source"] = extraction_source
result["processing_time_ms"] = elapsed_ms  # tính từ đầu request
return ScanResponse.model_validate(result)
```

## Response và quy tắc quyết định

`ScanResponse` trả `status`, `summary`, `recommendation`, `university`, `data_mode`, `domain`, `extracted`, `qr`, `checks`, `evidence`, `extraction_source` và `processing_time_ms`. Giữ các trường nullable của QR khi serialize, gồm `reason`, `url`, `account`, `bank_bin`, `amount`, `crc_valid`, `description` (nội dung chuyển khoản), `initiation_method` (`11` QR tĩnh, `12` QR động), `invoice_reference`, `payment_reference` và `student_id` (giá trị định danh hiển thị `[đã ẩn]`, xem mục trường động bên dưới). Ghi nguồn trích xuất thực tế; với request chỉ có URL, nguồn trích xuất có thể là `null`.

Trong chế độ `official`, backend đối chiếu tên trường trích xuất với alias trong registry. Khi xác định được trường, server đọc URL tài liệu học phí HTTPS đã cấu hình sẵn, hỗ trợ HTML và PDF có lớp văn bản. URL người dùng nhập tiếp tục được phân tích cục bộ. Server đọc trực tiếp nguồn đã đăng ký và dừng khi nguồn chuyển hướng. Kết quả có `OFFICIAL_TUITION_GUIDANCE` và bằng chứng `OFFICIAL_DOCUMENT` kèm `source_url`, `quote`, `retrieved_at` nếu lấy được nội dung đối chứng. Nguồn tạm thời không truy cập được hoặc thiếu đoạn đối chứng trả `UNKNOWN`.

`OFFICIAL_TUITION_POLICY=MISMATCH` cần hai căn cứ cho cùng hàng kiểm tra. Văn bản người dùng gửi phải có chỉ dẫn chuyển khoản trực tiếp ngoài cổng, và tài liệu phù hợp trong registry phải xác nhận chính sách áp dụng. Khi đủ căn cứ, quy tắc này có thể trả `RED` với request văn bản mà chưa có QR. Với HCMUTE, server có thể đọc phần giới thiệu tại cổng đối tác do trường công bố khi các tài liệu của trường không truy cập được. Tài liệu xác nhận địa chỉ cổng chỉ hỗ trợ kiểm tra địa chỉ. Số tiền, tài khoản và kỳ hạn tiếp tục cần bằng chứng phù hợp với từng khoản.

- **RED** khi có mâu thuẫn có căn cứ. Ví dụ `QR_ACCOUNT_MISMATCH` phải dẫn tới quote tài khoản trên trang và tài khoản khác trong QR của cùng khoản thu.
- **YELLOW** khi thiếu căn cứ cho kết luận thanh toán và chưa phát hiện mâu thuẫn độc lập. Chỉ có URL đúng hoặc chuyển khoản thủ công thiếu QR thuộc nhóm này. Với QR tĩnh, chỉ yêu cầu đối chiếu số tiền khi một bên có công bố hoặc nghiệp vụ đặt `amount_required=True`.
- **GREEN** khi các kiểm tra bắt buộc của phương thức đều đạt và các dữ kiện đưa vào đối chiếu đều khớp. Với VietQR, cần xác minh cả đích nhận tiền; với QR URL, cần xác minh kênh học phí đúng phạm vi.

Mỗi check trả `code, status, expected, actual, message, evidence_ids`; status là `PASS | MISMATCH | UNKNOWN`. Giá trị so sánh có thể là chuỗi, số, object, list hoặc `null`. Client tra ID trong `evidence` của chính response. Bằng chứng giữ `id, source, field, value` và các thuộc tính theo nguồn, như `quote` của trang hoặc `scope, synthetic, source_url, verified_at, valid_until` của registry.

### Trường VietQR động và dữ liệu công khai

| Trường | Nguồn và kiểu |
| --- | --- |
| `qr.initiation_method` | Chuỗi `11` cho tĩnh hoặc `12` cho động, lấy từ VietQR; `null` khi không có. |
| `student_id` | Chuỗi nullable. Trang dùng nhãn MSSV. QR dùng mẫu tham chiếu có nguồn còn hiệu lực của trường. |
| `invoice_reference` | Chuỗi nullable. Trang dùng nhãn hóa đơn. QR dùng TLV `62.01`. |
| `payment_reference` | Chuỗi nullable. Trang dùng nhãn mã tham chiếu. QR dùng TLV `62.05`. |
| `description` | Chuỗi nullable. Trang dùng nhãn nội dung chuyển khoản. QR dùng TLV `62.08`. |

Mã so sánh động gồm `QR_STUDENT_ID`, `QR_INVOICE_REFERENCE`, `QR_PAYMENT_REFERENCE`, `QR_DESCRIPTION`. Core so chuỗi gốc có quote. Response hiển thị `[đã ẩn]` cho các định danh và nội dung riêng tư có giá trị, kể cả trong `checks` và bằng chứng. Response ở chế độ `official` cũng ẩn số tài khoản. Backend bỏ query và fragment khỏi URL trang và URL QR hiển thị. Phần đối chiếu nội bộ vẫn dùng URL gốc.

Gemini nhận các cụm học phí và alias trường được chọn cục bộ. MSSV, mã hóa đơn, tham chiếu, nội dung chuyển khoản và thông tin người nhận được xử lý cục bộ. Khi bước chọn cụm gặp lỗi, hệ thống dùng fallback và bỏ qua yêu cầu Gemini. Khi dùng chung origin với backend, frontend gọi `/api/scan` trực tiếp. Với Extension có origin riêng, thêm chính xác `chrome-extension://<id>` vào danh sách `TRUSTGATE_ALLOWED_ORIGINS` trên server trước khi nghiệm thu.

## Nghiệm thu qua `POST /api/scan`

Năm file dưới đây là **body HTTP gửi nguyên trạng**. File [expected.json](../backend/fixtures/scan_contract/expected.json) riêng chứa verdict, trạng thái QR, giá trị và mã check cần xuất hiện. Tài khoản và BIN đều là dữ liệu demo.

| Fixture | Khác biệt trong request | Kỳ vọng sau khi serialize |
|---|---|---|
| [01 · Khớp](../backend/fixtures/scan_contract/01-green-matched.json) | Trang và ảnh A cùng ghi `000DEMOA`, 12.500.000 VND | GREEN, `QR_ACCOUNT_PASS`, `QR_DESTINATION=PASS` |
| [02 · Tráo QR](../backend/fixtures/scan_contract/02-red-swapped.json) | Giữ nguyên toàn bộ request 01, chỉ đổi ảnh sang tài khoản B | RED, `QR_ACCOUNT_MISMATCH` có hai nguồn, `QR_AMOUNT_PASS` |
| [03 · Chỉ URL](../backend/fixtures/scan_contract/03-yellow-url-only.json) | URL demo hợp lệ, text và ảnh đều null | YELLOW, `PAGE_DOMAIN=PASS`, `NOT_PROVIDED` |
| [04 · Chuyển thủ công](../backend/fixtures/scan_contract/04-yellow-manual.json) | Có trường, tài khoản và số tiền trên trang; không gửi ảnh | YELLOW, `method=BANK_TRANSFER`, `NOT_PROVIDED` |
| [05 · Chưa ghép được khoản](../backend/fixtures/scan_contract/05-yellow-unpaired.json) | Hai học kỳ cùng số tiền, khác tài khoản; một ảnh QR chưa gắn với học kỳ nào | YELLOW, QR vẫn `DECODED`, `PAYMENT_CONTEXT=UNKNOWN`; các so sánh phụ thuộc việc ghép khoản không được kết luận khớp hoặc mâu thuẫn |

Trên nhánh đã tích hợp route thật và `backend.schemas.ScanResponse`, chạy tại thư mục gốc:

```powershell
.\.venv\Scripts\python -m pytest tests/contract/scan_http.py -v
```

Bộ test khởi động app bằng FastAPI TestClient, đặt registry demo và gửi từng JSON vào route thực. Nó kiểm tra khai báo OpenAPI, JSON trên đường truyền, rồi validate và serialize lại bằng `ScanResponse` của ứng dụng. Nhánh còn thiếu route/schema hoặc vẫn trả 501 sẽ báo lỗi. Bật pipeline thật với LLM hoặc fallback của Dev 1. Test cố định ngày đối chiếu của verifier ở 12/12/2026, trong thời hạn của chính sách demo. Lệnh curl bên dưới dùng ngày do server đang chạy xác định.

Để thử riêng một request trên server demo đang chạy:

```powershell
curl.exe -H "Content-Type: application/json" --data-binary "@backend/fixtures/scan_contract/02-red-swapped.json" http://127.0.0.1:8000/api/scan
```

Trên nhánh chỉ có Dev 2, `python -m pytest tests/test_scan_fixtures.py -q` kiểm tra cùng body và cùng đáp án bằng core thật với claim đã gắn nhãn. Kết quả nghiệm thu HTTP được đo riêng bằng lệnh TestClient ở trên.

### Ví dụ gửi qua HTTP

```json
{"source":"web","url":"http://school.localhost/tuition"}
```

Đầu vào có ảnh thật cho ca GREEN và RED có thể tạo từ fixture bằng lệnh sau. Các ví dụ response rút gọn chỉ minh họa các trường quyết định giao diện cần đọc.

```bash
python -m demo.verify_qr demo/assets/dynamic/SV001.png --context demo/dynamic/SV001.json --request > scan-demo.json
curl -H 'Content-Type: application/json' --data-binary @scan-demo.json http://127.0.0.1:8000/api/scan
```

```json
{"status":"GREEN","data_mode":"demo","qr":{"status":"DECODED","initiation_method":"12"},"checks":[{"code":"QR_DESTINATION","status":"PASS"}]}
```
```json
{"status":"RED","data_mode":"demo","qr":{"status":"DECODED"},"checks":[{"code":"QR_ACCOUNT_MISMATCH","status":"MISMATCH"}]}
```
```json
{"status":"YELLOW","data_mode":"demo","qr":{"status":"NOT_PROVIDED"},"checks":[{"code":"PAGE_DOMAIN","status":"PASS"}]}
```

## API nhập liệu của starter

## Base URL
- Local Demo: `http://localhost:8000`
- Swagger OpenAPI tự động: `http://localhost:8000/docs`

## 5 Endpoints cốt lõi

### 1. `GET /health`
Kiểm tra server đang chạy.
```json
{ "status": "ok", "service": "hackathon-data-centric-backend" }
```

### 2. `POST /api/ingest/csv` (hoặc `POST /api/ingest/demo` · `POST /api/ingest`)
Nạp dữ liệu vào pipeline → Validate Pydantic (lọc dòng bẩn) → Chặn trùng `source_key` → Lưu SQLite → Hybrid Scoring + AI Enrichment (có Cache & Fallback).
```json
{
  "job_id": 1,
  "source_name": "sample_seed.csv",
  "status": "DONE",
  "total_rows": 9,
  "valid_rows": 6,
  "duplicate_rows": 1,
  "invalid_rows": 2,
  "errors": [
    { "row_index": 7, "source_key": "REC-003", "reason": "Bản ghi trùng source_key (đã chặn)" }
  ],
  "created_at": "2026-12-12T08:00:00Z"
}
```

### 3. `GET /api/dashboard/summary`
Trả KPI tổng hợp + số liệu vẽ biểu đồ Chart.js.
```json
{
  "total_items": 6,
  "high_risk_count": 2,
  "medium_risk_count": 2,
  "low_risk_count": 2,
  "avg_risk_score": 47.25,
  "total_jobs": 1,
  "total_rejected_or_dup_rows": 3,
  "by_category": { "Nhóm 1": 2, "Nhóm 2": 2, "Nhóm 3": 2 },
  "by_risk_level": { "HIGH": 2, "MEDIUM": 2, "LOW": 2 }
}
```

### 4. `GET /api/items?risk_level=&category=&limit=100`
Danh sách bản ghi đã chuẩn hóa, xếp theo `risk_score` giảm dần.

### 5. `GET /api/items/{id}` · `GET /api/jobs` · `GET /api/audit`
Xem chi tiết 1 bản ghi (bằng chứng Rules/SQL + giải thích AI + nguồn `gemini|cache|fallback`), lịch sử ingestion jobs và nhật ký kiểm toán (audit logs).
