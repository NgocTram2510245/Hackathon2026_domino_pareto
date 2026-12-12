# Luồng truy xuất

Claim đủ điều kiện đưa các từ khóa phí, năm học và học kỳ vào bộ xếp hạng. Công cụ đọc cache hoặc tài liệu mồi phù hợp, theo liên kết PDF, mở danh mục thông báo khi chứng cứ còn thiếu và xếp lại ứng viên bằng cụm từ đồng nghĩa. Truy vấn chỉ so khớp metadata và liên kết trong backend. Nội dung thực, hostname cuối, mã HTTP và hash mới được dùng khi lập chứng cứ.

Ngân sách mặc định gồm ba biến thể truy vấn, sáu URL và bảy giây cho bước nguồn chính thức. Harness có thời hạn toàn lượt riêng. Cache tiến trình có TTL 900 giây, tối đa 32 URL. Tắt `OFFICIAL_LIVE_SEARCH_ENABLED` để chỉ dùng bản lưu còn hạn. Mỗi lượt tìm ghi các URL đã thử, trạng thái đọc và giới hạn đã chạm. Gemini chỉ có thể được gọi ở bước trích xuất ngữ cảnh có sẵn.
