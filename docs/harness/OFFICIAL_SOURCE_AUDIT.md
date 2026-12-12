# Audit nguồn xác minh nghĩa vụ đóng tiền

Baseline `bea39fc` trên `harness-version`, được lưu bằng tag cục bộ `pre-official-source-verification` trước khi sửa mã.

| Thành phần | Baseline | Tích hợp |
| --- | --- | --- |
| Điều phối | `backend/harness.py` có tool enum, trạng thái mỗi lượt, ngân sách, recovery và trace | Thêm công cụ đối chiếu nghĩa vụ và dùng cùng ngân sách |
| Trích xuất | `backend/ai_extractor.py` gắn bằng chứng cho yêu cầu học phí, hỗ trợ Gemini có fallback | Dùng lại kết quả trường và ngữ cảnh. Bổ sung nhận diện loại khoản thu, đối tượng, thời gian |
| Nguồn | Registry trường phân biệt official/demo. `backend/official_guidance.py` đọc hướng dẫn về phương thức từ URL cấu hình | Danh mục nguồn công văn HCM-UTE riêng theo mục đích; dùng lại parser HTML cơ sở và pypdf |
| Truy xuất | Hướng dẫn có cache theo cửa sổ. Chưa có bộ tìm công văn theo yêu cầu, Gemini Search, chỉ mục văn bản hoặc embedding | Tìm theo từ khóa trên danh mục HTML và cache tài liệu công khai trong tiến trình |
| Quyết định | `backend/verification.py` đưa bằng chứng cho verifier, Harness đối chiếu hành trình theo phiên | Hợp nhất chứng cứ nghĩa vụ vào cùng kết quả. Giữ các kiểm tra đích nhận và hành trình |
| Người dùng | Web App và Extension gọi cùng `POST /api/scan`. Cổng mô phỏng có các tình huống thanh toán và QR tổng hợp | Cả hai hiển thị cùng chứng cứ. Demo có trang ca nghĩa vụ riêng |

Mã nền đã có unit, regression, HTTP contract và bộ Playwright cho quét QR. Harness chưa có bộ trích xuất chính sách công văn bằng model hoặc công cụ tìm kiếm web tổng quát. Luồng mới dùng danh mục công khai HCM-UTE làm search provider.
