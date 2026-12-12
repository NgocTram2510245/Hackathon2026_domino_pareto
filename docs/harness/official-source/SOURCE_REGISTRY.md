# Danh mục nguồn

HCM-UTE dùng mã `HCMUTE` đã có trong `data/universities.json`. `data/official_payment_sources.json` khai báo đúng hostname của Phòng Kế hoạch – Tài chính và máy chủ đính kèm. Nguồn xác minh ngày 13/12/2026 theo giờ Việt Nam. [Danh mục của Phòng Kế hoạch – Tài chính](https://fpo.hcmute.edu.vn/bai-viet/danh-muc/bai-viet)

Thêm trường bằng bản ghi nhận diện trong registry chính, rồi thêm danh mục thông báo, URL tài liệu mồi và hostname thực tế vào registry nguồn công văn. Kiểm tra hostname, đường dẫn, redirect và phạm vi nguồn trước khi thêm. Khi đối chiếu nghĩa vụ cho cổng mô phỏng `DEMO-UTE`, backend dùng danh mục HCM-UTE. Các fixture công văn tổng hợp chỉ dùng trong unit test.
