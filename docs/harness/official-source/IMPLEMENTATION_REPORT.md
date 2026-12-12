# Bàn giao

Làm việc trên `harness-version`, baseline `bea39fc`, tag cục bộ `pre-official-source-verification`. Thay đổi giữ trong working tree.

| Hạng mục | Trạng thái | Điểm tích hợp |
| --- | --- | --- |
| Nhận diện yêu cầu, xác định trường và phạm vi | IMPLEMENTED | `backend/obligation_claim.py`, trường từ registry cùng trích xuất hiện có |
| Tìm danh mục chính thức, cache, PDF/HTML | IMPLEMENTED | `backend/official_obligation.py`, `backend/official_documents.py`, `data/official_payment_sources.json` |
| So sánh tiền cố định và chặn kết luận khi thiếu scope | IMPLEMENTED | `backend/obligation_matching.py`, trích dẫn có trang và dấu vết |
| Chính sách sửa đổi và nghĩa vụ cá nhân | PARTIAL | Bất định khi có mâu thuẫn hoặc thiếu hóa đơn, chưa có đối chiếu ngoại lệ hoặc chuỗi sửa đổi đầy đủ |
| Quyết định, API và Trace | IMPLEMENTED | `backend/harness.py`, `backend/verification.py`, `POST /api/scan` |
| Hai giao diện và cổng mô phỏng | IMPLEMENTED | `extension/official-payment.js` dùng chung, route `/official-notice-demo` |
| Gemini Google Search | BLOCKED trong phép thử | HTTP 429 từ model đang cấu hình. Danh mục trường hoạt động độc lập |
| OCR, tìm kiếm toàn web, benchmark đa trường | PARTIAL | Xem giới hạn và số đo thực nghiệm |

Lệnh chạy, các tình huống demo và kết quả nguồn thật ở [Demo Guide](DEMO_GUIDE.md) và [Test Report](TEST_REPORT.md). Bật xác minh bằng `OFFICIAL_SOURCE_VERIFICATION_ENABLED=1` với Harness hoạt động.
