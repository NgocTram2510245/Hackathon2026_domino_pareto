# Báo cáo triển khai

Bản 0.3.0 đồng bộ `origin/main` tại `8fcef82` bằng fast-forward trên `harness-version`, bảo toàn thay đổi Harness trước đó qua autostash đã áp lại thành công. Hai commit mới của main bổ sung tài liệu bàn giao và `eval/check_gemini_live.py`. Tính năng Gemini hiện dùng API `generateContent` cho văn bản.

- Script live dùng chung transport và kiểm tra schema của sản phẩm, hỗ trợ `--pipeline harness|baseline|both`, khôi phục cấu hình môi trường sau mỗi kiểm tra và chỉ in mã lỗi đã lọc.
- Transport nhận timeout theo ngân sách còn lại. Tool event truyền `retryable` từ lỗi Gemini đến router, sửa trường hợp retry HTTP 400/404.
- `harness.ai_analysis` truyền trạng thái, model, số lần gọi, lý do và mã lỗi độc lập với execution trace. Popup và Web App hiển thị trạng thái AI, dữ kiện trích xuất và thông báo lỗi dễ hiểu.
- Mã kết thúc phân biệt hết ngân sách scan với công cụ không khả dụng. Chín ca kiểm thử bổ sung bao phủ retry HTTP, cấu hình tắt model, recovery thành công khi tắt trace và chẩn đoán Gemini an toàn.

Phạm vi bản 0.3.0 tập trung tích hợp Gemini thật và ổn định Harness. Khả năng tìm thông báo học phí theo ngữ cảnh và đối chiếu nguồn mới được để ở giai đoạn sau. Bộ đọc hướng dẫn theo URL cấu hình sẵn đã có từ baseline vẫn theo hành vi hiện hữu.

| Thành phần | Trạng thái và tích hợp |
| --- | --- |
| Harness Backend | **IMPLEMENTED.** `backend/harness.py` quản lý state, lựa chọn tool, ngân sách thực thi, trace và recovery. `backend/main.py` gọi Harness ở endpoint hiện có. Cờ tắt chạy pipeline cũ. |
| Gemini và Regex | **IMPLEMENTED.** `ai_extractor.py` và `llm_provider.py` dùng kết quả cục bộ trước, schema, tối thiểu hóa và đối chiếu trích dẫn khi gọi model. Có xác minh cả đường fallback và gọi Gemini thật với fixture tổng hợp. |
| QR và binding | **IMPLEMENTED** trong phạm vi định dạng hiện có. Dùng decoder/parser hiện có, phân biệt loại/CRC/binding/cặp BIN-tài khoản. Nhiều mã có chú thích rõ có thể loại trừ theo ứng viên, trường hợp chưa chắc chắn yêu cầu người dùng chọn ảnh. Gmail thật còn cần kiểm thử. |
| Evidence | **IMPLEMENTED.** Dùng EvidenceBook, luật bắt buộc của verifier và nguồn đã có. Bổ sung kiểm tra đích ghi bằng văn bản và bằng chứng mâu thuẫn hành trình. Không có nguồn xác minh độc lập tên người nhận. |
| Journey | **PARTIAL.** `backend/harness_journey.py`, `extension/payment-session.js`, `background.js` và popup nối các bước đã chọn của cổng. Đối chiếu MSSV/hóa đơn/tham chiếu/số tiền khi có bằng chứng. Nhận diện đầy đủ trên cổng bất kỳ và cơ chế tích hợp nhiều worker còn ngoài kiểm thử. |
| Agent Activity và Web App | **IMPLEMENTED.** Popup hiển thị trace sau khi hoàn tất. Web App hiển thị bước xác minh, kết quả recovery, bằng chứng và hành trình. Handoff dùng nguyên kết quả scan cũ. |
| Pre-Payment Guardian | **PARTIAL.** Chọn bật để nhận nhắc cục bộ trên document đang mở. Có debounce, theo dõi thay đổi DOM, không phát request tự động. Cảnh báo dựa trên verdict vẫn đến từ scan. |
| Demo và bản phân phối | Cổng React/Vite giữ luồng học phí của SV giả lập và dùng API qua tiện ích như bình thường. Thư mục `extension/` là gói MV3 có thể nạp trên Chrome. |

## Sửa lỗi và quyết định kỹ thuật

- Gmail fallback trước đây quét cả viewport. Giới hạn phạm vi DOM và bitmap đối với thân thư được nhận diện, với fixture Chromium độc lập xác minh vùng khác bị loại.
- Core dùng chung cho ảnh và raw, và API giữ công tắc chính sách official đối với VietQR động. Giữ hành vi YELLOW khi chỉ có đích ghi bằng văn bản nhưng còn thiếu căn cứ ghép với thao tác.
- Tài khoản đúng có thể được đối chứng qua BIN/tài khoản khi VietQR không chứa tên. Tên trong tag 59 hoặc trên trang được đánh dấu là quan sát, xử lý qua lớp lọc response.
- Thay đổi tài khoản ngoài danh sách mở tự thân chưa đủ cho RED. Demo đổi tài khoản dùng QR khác chính cặp tài khoản được hiển thị trên cổng học phí mô phỏng.
- Journey cần người dùng bắt đầu và quét các bước, dùng capability trong phiên thay cho duy trì lịch sử toàn bộ tab. Thời hạn backend và số lượng mục được giới hạn.
- Bỏ hai tham chiếu nền CSS trỏ tới ảnh đã bị xóa ở baseline, giữ nền màu sẵn có.
