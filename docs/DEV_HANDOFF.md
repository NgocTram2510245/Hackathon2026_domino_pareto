# Bàn giao DEV 1, DEV 2 và DEV 3

| Vai trò | Phần việc |
| --- | --- |
| DEV 1 | FastAPI, schema, điều phối decode, trích xuất cục bộ, chọn đầu vào gửi Gemini và serialize kết quả. |
| DEV 2 | Parser/decoder VietQR, danh mục trường, mẫu tham chiếu, quy tắc GREEN/YELLOW/RED, fixture và đánh giá core. |
| DEV 3 | Web App/Chrome Extension, thu thập tối thiểu URL, văn bản và ảnh QR được chọn, gọi `/api/scan`, hiển thị kết luận và bằng chứng. |

## Chạy backend và kiểm tra nhanh

```bash
python -m pip install -r backend/requirements.txt
TRUSTGATE_DATA_MODE=demo python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Trong PowerShell đặt `$env:TRUSTGATE_DATA_MODE = 'demo'` trước khi chạy Uvicorn. Gemini là tùy chọn, cấu hình `GEMINI_API_KEY` và `GEMINI_MODEL` trong `backend/.env`, hoặc dùng fallback mặc định. Chế độ mặc định dùng danh mục `official`. Bật mock qua `TRUSTGATE_ENABLE_MOCKS=1` nếu chỉ kiểm tra trình bày. Có thể mở trang CSV hiện tại tại `/`. Swagger nằm tại `/docs`.

```bash
python -m pytest tests/ tests/contract/scan_http.py -q
python -m eval.dev2
python -m demo.verify_qr demo/assets/dynamic/SV001.png --context demo/dynamic/SV001.json --request > scan-demo.json
curl -H 'Content-Type: application/json' --data-binary @scan-demo.json http://127.0.0.1:8000/api/scan
```

Ở chế độ demo, kết quả `SV001` dự kiến `GREEN`, `qr.initiation_method=12` và `QR_STUDENT_ID=PASS`. `student_id` và tham chiếu được hiển thị dưới dạng `[đã ẩn]`. Giữ các tham số cá nhân khỏi log, console và ảnh chụp màn hình demo.

## Kết nối giao diện

1. Gửi `source=web` hoặc `source=extension`, kèm URL, văn bản tối thiểu và ảnh PNG/JPEG base64 khi có. Cắt ảnh còn một QR thuộc khoản đã chọn.
2. Chỉ render `status`, `summary`, `recommendation`, `checks` và bằng chứng đã được API giới hạn. Gắn trích dẫn qua `evidence_ids`. Trình bày `YELLOW` là chưa đủ căn cứ.
3. Khi Extension có ID, cấu hình origin chính xác trong `TRUSTGATE_ALLOWED_ORIGINS`, thêm quyền host loopback, rồi nghiệm thu request và xử lý 422 từ Extension thực tế. Dùng text node hoặc escape nội dung do API trả về.
4. Trước khi bật VietQR động chính thức, thu nguồn tài khoản, BIN, quy ước tham chiếu và phạm vi học phí từ trường. Giữ dữ liệu demo tổng hợp trong danh mục riêng.

[Contract API và ví dụ](api_contract.md) · [Bộ kiểm thử DEV 2](dev2.md)
