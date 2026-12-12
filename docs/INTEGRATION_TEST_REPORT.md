# Báo cáo kiểm thử tích hợp TrustGate

## Môi trường và lệnh

Kiểm thử Python 3.10 trên Windows, với source nằm trong workspace WSL. Dùng dependency trong `backend/requirements.txt`. Kiểm thử offline đặt `GEMINI_API_KEY` rỗng trước khi import backend. Lượt Gemini thật dùng key cục bộ và dữ liệu tổng hợp. Ngày chính sách của fixture core là 12/12/2026.

```bash
python -m pytest tests/ tests/contract/scan_http.py -q
python -m eval.dev2
node --check < frontend/app.js
```

Đã chạy thêm Uvicorn trên loopback và gửi 5 fixture HTTP dùng chung, `SV001`, QR tráo MSSV, QR minh họa và ca MyBK. Hai ca động được so với kết quả core trên cùng ảnh và hồ sơ.

## Kết quả đo

| Phép thử | Trước tích hợp | Sau tích hợp |
| --- | --- | --- |
| Pytest DEV 1 kèm HTTP contract | 131 đạt, 0 lỗi, 0 bỏ qua | 171 đạt, 0 lỗi, 0 bỏ qua, 2 cảnh báo deprecation của thư viện |
| Core trên nhánh DEV 2 nguồn `7bd8d0e` | 96 test đạt. Benchmark 32/32 đạt | Core tích hợp benchmark 32/32 đạt |
| Nghiệm thu VietQR động qua `/api/scan` | 2/10 khớp chuẩn. `SV001` trả `YELLOW / UNSUPPORTED_INITIATION` | 10/10 regression test đạt. Qua Uvicorn thật, `SV001` cho `GREEN` ở cả core và API. |
| QR tráo MSSV giữ nguyên mã hóa đơn | Core DEV 2 trả RED. API DEV 1 chưa đọc được ảnh động | Core và API đều `RED`. `QR_STUDENT_ID=MISMATCH`. Trường hợp MSSV và mã hóa đơn cùng lệch giữ `PAYMENT_CONTEXT=UNKNOWN`. |
| QR của biểu mẫu khác, QR minh họa | Ca tái hiện trả `RED` do lệch tài khoản | `YELLOW`, `PAYMENT_CONTEXT=UNKNOWN`; không có kết luận lệch tài khoản. Ca tên miền mạo danh độc lập vẫn `RED`. |
| Biên dữ liệu Gemini | MSSV tổng hợp xuất hiện trong payload mô phỏng; CSV gửi cả dữ liệu bản ghi | Test mock xác nhận chỉ gửi cụm công khai, không có MSSV/email/số điện thoại/tham chiếu/PII mẫu. Test lỗi chuẩn bị đầu vào xác nhận không gọi provider. Luồng CSV chỉ gửi số liệu rủi ro. |
| Gemini thật | Baseline riêng 5 fixture HTTP đúng verdict | 7/7 request có văn bản dùng Gemini thật trong lượt live. Ca MyBK giữ `RED` với trích dẫn chính thức. |
| Frontend | Trang CSV cũ | Node kiểm tra cú pháp đạt. Test CORS xác nhận origin local hợp lệ và origin ngoài danh sách bị từ chối. |

Benchmark core dùng ảnh tổng hợp, trích xuất gắn nhãn và decoder thật. Kết quả đo gồm 11/11 ca RED đúng, 0 báo đỏ trên 6 ca hợp lệ và 29/29 ảnh QR đơn đọc được. Số liệu áp dụng cho fixture.

## Chặn nghiệm thu

- Chưa có frontend TrustGate hoặc Chrome Extension trong các nhánh đã kiểm tra. Nghiệm thu UI và thao tác chọn ảnh cần bản DEV 3.
- Tài khoản và quy ước tham chiếu của trường thật còn thiếu nguồn xác minh. VietQR động chính thức giữ trạng thái tắt mặc định.
- Dữ liệu sinh viên thật nằm ngoài phạm vi các lượt test. Lượt Gemini thật dùng chuỗi tổng hợp và chỉ gửi các cụm ngữ cảnh được chọn.
