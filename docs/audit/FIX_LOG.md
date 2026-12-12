# TrustGate AI · Nhật ký sửa

Audit áp dụng trên working tree của nhóm, không sửa lịch sử hoặc đẩy thay đổi. Tệp liệt kê bên dưới có thể chứa thêm các thay đổi đã có hoặc được nhóm thực hiện đồng thời. Baseline là working tree lúc bắt đầu. Không tính các thay đổi của nhóm vào phần audit.

| Tệp sửa trong audit | Trước | Sau |
| --- | --- | --- |
| `backend/ai_extractor.py` | Parser lấy chữ số bỏ qua dấu âm. Khoản bằng 0 không có chẩn đoán riêng. | Giữ dấu âm khi đọc số. Không xuất claim số tiền không dương để đối chiếu. Truyền tín hiệu nội bộ. |
| `backend/main.py`, `backend/verification.py`, `backend/verifier.py` | Core không có tín hiệu số tiền không dương từ trang. | Trả `PAGE_AMOUNT=UNKNOWN` với hướng dẫn đối chiếu. Giữ quyền ưu tiên các mâu thuẫn độc lập. |
| `extension/popup.js`, `extension/popup.html` | Giữ payload trong popup và đặt vào URL khi mở chi tiết. Kết thúc request không kiểm tra lại tab. Demo chưa có chỉ báo riêng trong kết quả popup. | Giữ response API. Tạo tab loopback chờ tải, chuyển kết quả trong bộ nhớ vào document đúng URL rồi mở tab. Có lỗi handoff riêng, kiểm tra lại tab sau response và nhãn dữ liệu mô phỏng. |
| `frontend/app.js` | Nhận `#scan=`, nạp lại input và gửi lại POST. Callback vẫn có thể cập nhật sau khi xóa. | Nhận response trong bộ nhớ, dùng chung renderer, bỏ marker. Handoff cũ yêu cầu tải lại extension. Xóa form cũng vô hiệu callback của lượt trước. |
| `tests/test_integration_regressions.py` | Chưa có hồi quy số tiền âm đa dạng. | Thêm 4 ca HTTP giữ đúng YELLOW và chẩn đoán số tiền. |
| `tests/qr-browser.cjs` | Kiểm tra Web App nhận input và quét lại. | So response toàn phần, xác nhận 0 POST phụ ở ca URL, kiểm tra clear khi request đang chạy, portal mở đúng kết quả. Có override cổng dành cho bản sao extension thử nghiệm. |
| `docs/audit/{AUDIT_REPORT,ISSUE_TRACKER,TEST_MATRIX,FIX_LOG,DEMO_READINESS,PRODUCT_REVIEW}.md` | Chưa có bộ báo cáo cho lần audit này. | Thêm báo cáo, phân loại mức độ, bảng test, kết quả build và demo. |

## Bằng chứng trước và sau

- TG-01 xác nhận qua HTTP trước sửa. Ba dạng số âm cho GREEN. Ca `0 VND` chỉ YELLOW chung. Sau sửa 4/4 trả đúng chẩn đoán. Suite nguyên vẹn tăng từ 215 lên 219 ca đạt.
- TG-02 xác nhận theo luồng cũ của source và Chromium. Hồi quy mới chứng minh Web App hiển thị JSON bằng về giá trị với API response của popup, giữ bằng chứng và không phát sinh scan thứ hai trong ca URL.
- TG-06 kiểm tra clear bằng request bị giữ lại trong Chromium. Khi server trả về, form giữ empty state và nút quét đã hoạt động trở lại. Kiểm tra tab sau POST đã đi qua suite thông thường, chưa chạy ca chuyển tab chủ động trong thời gian chờ.
- Browser baseline 14/14 ca con. Hồi quy mới 15/15 ca con trên API mới. Runner tính cả suite cha nên ghi 15 và 16. Hai lần build Vite, kiểm tra cú pháp Node và `git diff --check` đều đạt trong WSL.

## Tương thích và tác động phụ

- API request và enum giữ nguyên. Mã check `PAGE_AMOUNT` được thêm vào danh sách `checks` kiểu mở. Các client biết hiển thị code và message tiếp tục đọc được response. Dòng `0 VND` trong phần phụ có thể làm một thông báo học phí YELLOW, cần xác định vai trò của từng dòng trước khi nới luật.
- Bộ chi tiết mới yêu cầu popup và Web App cùng phiên bản. Link raw `#scan=` cũ sẽ được gỡ khỏi thanh địa chỉ và hiện hướng dẫn quét lại. Chi tiết mở từ extension tồn tại trong bộ nhớ của tab. Refresh khởi tạo lại Web App.
- Xóa form bỏ phản hồi ở UI. Request đã gửi có thể tiếp tục xử lý trên server. Chưa thêm thay đổi API để hủy xử lý.
- Một lệnh tạo môi trường kiểm thử đã tạo nhầm `bin`, `lib`, `lib64` và `pyvenv.cfg` ở gốc checkout. Bốn mục đã được xác minh theo `pyvenv.cfg` và chuyển ra `/tmp`. Môi trường `.venv` có sẵn và công việc của nhóm vẫn được giữ.
