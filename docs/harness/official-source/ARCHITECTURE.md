# Kiến trúc

`POST /api/scan` → Harness → ngữ cảnh, QR và registry → xác minh nghĩa vụ → Verification Engine → đối chiếu hành trình → response. Công cụ `verify_official_payment_obligation` chạy qua registry công cụ của Harness sau khi định danh trường. Các tham số công cụ được tạo trong backend. Nội dung tài liệu không quyết định công cụ nào được chạy.

`official_obligation.py` chịu trách nhiệm tìm và gom tài liệu, `official_documents.py` kiểm tra nguồn, đọc và tạo dấu vết, `obligation_matching.py` đối chiếu. `verification.py` thêm kiểm tra và chứng cứ. Trạng thái đỏ từ đích nhận hoặc hành trình vẫn có hiệu lực.
