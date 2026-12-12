# API

`POST /api/scan` giữ request và các trường kết quả hiện có. `obligation_verification` có thể null nếu tính năng tắt hoặc không áp dụng. Khi có, object chứa `claim`, `status`, `claimed_amount`, `official_amount`, `difference_amount`, `material_conflict`, `field_comparisons`, `official_citations`, `sources_checked` và thông tin ngân sách. `OFFICIAL_AMOUNT_MISMATCH` là reason code của bất nhất trọng yếu về số tiền.

Các kiểm tra đích tiếp tục nằm trong `checks` và kết quả hành trình nằm trong `journey`. Cả Web App và Extension xử lý response thiếu trường mới. Swagger hiển thị schema typed khi backend đang chạy tại `/docs`.
