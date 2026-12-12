# TrustGate API cho DEV 1 và DEV 3

Chạy từ thư mục gốc của repo.

```bash
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

| Endpoint | Kết quả |
| --- | --- |
| `GET /api/health` | Trạng thái FastAPI |
| `GET /docs` | Swagger và schema Pydantic |
| `GET /api/universities` | Danh sách trường từ registry được chọn trên server |
| `POST /api/scan?mock=RED` | Phản hồi mô phỏng cho DEV 3 khi đặt `TRUSTGATE_ENABLE_MOCKS=1`. |
| `POST /api/scan` | Trích xuất văn bản, giải mã QR và trả kết quả xác minh |

Dán body sau vào Swagger để thử các kịch bản mock.

```json
{
  "source": "web",
  "url": "https://university.example/payment",
  "page_text": "Trường Đại học Demo. Số tài khoản: DEMO_ACCOUNT_A",
  "qr_image_base64": null
}
```

`source` nhận `web` hoặc `extension`. Cung cấp ít nhất một trong ba trường còn lại. Ảnh nhận PNG/JPEG dưới dạng base64 thuần hoặc data URI từ `FileReader`, tối đa 3 MiB, 8 triệu pixel và 8.192 pixel mỗi chiều. `page_text` tối đa 10.000 ký tự. Request sai schema trả `422`.

[mock_response.json](mock_response.json) chứa các phản hồi mô phỏng dùng được khi làm UI offline. Query `mock` chọn một phản hồi cố định, độc lập với nội dung request hợp lệ. Mặc định mock tắt và query `mock` trả `404`. Đặt `TRUSTGATE_ENABLE_MOCKS=1` trong môi trường hoặc `backend/.env` rồi khởi động lại để dùng mock trên API. `TRUSTGATE_DATA_MODE=demo` chọn dữ liệu demo cho quy trình xác minh thật. API điền các trường tùy chọn còn thiếu theo schema. Phản hồi mock có `data_mode: "demo"` và `extraction_source: null`. [error_response.json](error_response.json) cung cấp mẫu lỗi `422`.

| `mock` | Bối cảnh cần mô phỏng | Kết quả quan trọng |
| --- | --- | --- |
| `GREEN` | Website và QR cùng khoản thu, khớp dữ liệu trường | `GREEN`, `PAGE_DOMAIN = PASS`, `QR_ACCOUNT_PASS = PASS` |
| `RED` | Tài khoản website khác tài khoản QR của cùng khoản thu | `RED`, `QR_ACCOUNT_MISMATCH = MISMATCH` |
| `YELLOW` | Chỉ có URL của kênh hợp lệ | `YELLOW`, `PAGE_DOMAIN = PASS`, `qr.status = NOT_PROVIDED` |
| `YELLOW_MANUAL_NO_QR` | Hướng dẫn chuyển khoản thủ công, thiếu QR | `YELLOW`, `method = BANK_TRANSFER`, `qr.status = NOT_PROVIDED` |
| `YELLOW_UNLINKED_QR` | Đọc được QR nhưng chưa ghép với khoản thu hiển thị | `YELLOW`, `qr.status = DECODED`, `PAYMENT_CONTEXT = UNKNOWN` |

Web App được serve cùng origin tại `http://127.0.0.1:8000/`. Extension dùng `source: "extension"`, gọi cùng API từ popup hoặc service worker và khai báo `host_permissions` cho `http://127.0.0.1:8000/*`.

## Contract tích hợp DEV 1 và DEV 2

- DEV 1 chuyển `domain` có `url` gốc với đường dẫn đối tác, cùng `guarded_extracted` đã kiểm tra theo `page_text`. Dùng `PAY_TUITION`, `TUITION` và `VIETQR`, `BANK_TRANSFER` hoặc `PAYMENT_URL`. Schema chuyển alias `URL` thành `PAYMENT_URL`. Tài khoản và bank BIN là chuỗi. Số tiền là số nguyên VND. Mỗi giá trị được dùng để so sánh phải có quote đã đối chiếu.
- `/api/scan` gọi `verify_payment(domain, guarded_extracted, image, same_payment_request=...)` với bytes đã kiểm tra hoặc `None`. Ảnh sai ở request hoặc `INVALID_IMAGE` từ core ánh xạ sang `422`. Ảnh hợp lệ nhưng không đọc được QR trả `200` với `UNREADABLE`. Bỏ qua ảnh trả `NOT_PROVIDED`.
- Dùng ID của registry đã chốt (`DEMO`, `HCMUT`, `HCMUTE`). Backend chọn `demo` hoặc `official`. Bản ghi trường có `account_policy` và nguồn kèm phạm vi, ngày xác minh, hạn hiệu lực nếu có. Mâu thuẫn web–QR có bằng chứng từ cùng một khoản có thể cho `RED` khi chưa nhận diện được trường.
- Backend đặt `same_payment_request=True` khi xác định QR thuộc khoản thu cụ thể. Khi chưa ghép được, các phép so sánh phụ thuộc vào ghép khoản trả `UNKNOWN`. URL đúng hoặc chuyển khoản thủ công mà thiếu QR cho `YELLOW` nếu không có mâu thuẫn độc lập. QR tĩnh thiếu số tiền ảnh hưởng kết luận khi trang nêu số tiền hoặc nghiệp vụ yêu cầu đối chiếu.
- Dùng `PAGE_DOMAIN` và `QR_ACCOUNT_MISMATCH` cho các fixture tương ứng. Kiểm thử tra `evidence_ids` trong chính response và đối chiếu `source`, `field`, `value`. ID có phạm vi trong từng response.

### Chạy Gemini hoặc fallback

Backend đọc `GEMINI_API_KEY` và `GEMINI_MODEL` từ biến môi trường hoặc `backend/.env` cục bộ. Có thể sao chép cấu trúc từ `backend/.env.example`. Model mặc định là `gemini-3.5-flash-lite`. Khi có key và phản hồi Gemini cung cấp ít nhất một claim qua được kiểm tra quote, API trả `extraction_source: "llm"`. Thiếu key hoặc lỗi provider thì trích xuất cục bộ và trả `"fallback"`. Request chỉ có URL hoặc QR có `extraction_source: null`.

```bash
python -m pytest tests/contract/scan_http.py -q
```

Lệnh này gửi năm [fixture HTTP](scan_contract) vào route thật. Có thể dùng `TRUSTGATE_DATA_MODE=demo` trên server để chạy cùng fixture tại localhost.

Backend khởi tạo SQLite của starter khi có request đến luồng nhập liệu hoặc dashboard. `POST /api/scan` và `/api/universities` dùng dữ liệu trường JSON nên có thể chạy khi SQLite của starter chưa sẵn sàng.
