# TrustGate AI · Đánh giá logic sản phẩm

TrustGate hỗ trợ sinh viên và người thanh toán đối chiếu dấu hiệu trong một yêu cầu học phí. Giá trị hiện tại rõ nhất ở việc phát hiện tài khoản, BIN, số tiền và định danh mâu thuẫn trong một khoản đã ghép đủ căn cứ. Giá trị tiếp theo là dẫn người dùng đến nguồn đối chứng rõ ràng khi thiếu dữ liệu.

| Vấn đề và đối tượng | Tình huống và hậu quả | Giải pháp tối thiểu, ưu tiên demo |
| --- | --- | --- |
| Sinh viên đọc số tiền điều chỉnh, giảm trừ hoặc số dư bằng 0 | Dấu âm từng biến thành số phải nộp dương và cho GREEN. `0 VND` có thể là học phí, phí phụ hoặc một dòng tổng khác. | Đã chặn false GREEN. Trước khi hỗ trợ nhiều dòng số tiền, chốt đâu là tiền phải nộp và giữ quote đúng nhãn. TG-01, TG-12. |
| Phụ huynh mở chi tiết hoặc quét hộ | Một lần quét đã có bằng chứng, lần quét tự động thứ hai có thể nhận nguồn và kết luận khác. Người xem thường hiểu hai màn hình là một lượt. | Handoff đã dùng chính response đầu tiên. Khi người xem nhập dữ liệu khác, lượt Web App mới được tạo rõ ràng. TG-02. |
| Người nhận email chuyển tiếp, báo học phí kèm khảo sát | Vùng viewport có một QR đọc được chưa chứng minh QR thuộc đoạn học phí. Người dùng khó phát hiện khi có nhiều khoản cùng số tiền. | Sau demo, giữ khối DOM/caption/nguồn vào metadata hoặc yêu cầu chọn đúng mã khi thiếu ID. Chỉ gọi đủ căn cứ khi đã ghép khoản. TG-03. |
| Sinh viên đã nộp, nộp một phần hoặc được người khác nộp hộ | Danh mục host và tài khoản không trả số dư, người sở hữu hóa đơn hay vòng đời QR. | Trong demo giới hạn theo nguồn. Mở rộng cần đối tác trường, định danh hóa đơn, trạng thái và thời điểm kiểm chứng. TG-04. |
| Người dùng phổ thông nhận YELLOW ở Gmail hoặc trang không liên quan | Người dùng có thể tưởng mọi trang lạ bị cảnh báo lừa đảo, hoặc hiểu số check khớp là xác suất an toàn. | Thiết kế thông báo riêng cho chưa thấy yêu cầu thanh toán, chưa đủ bằng chứng, ngoài phạm vi và lỗi công cụ. Thử nội dung với sinh viên/phụ huynh. TG-05, TG-09. |
| Người dùng quan tâm riêng tư | Bấm quét là hành vi rõ ràng nhưng payload text rộng và tùy trang. Người xem chưa biết phần nào sẽ gửi cho local server. | Giữ ảnh xử lý cục bộ. Cho chọn đoạn/thư đang kiểm tra, loại dữ kiện ngoài phạm vi trước POST, nêu dữ liệu gửi cụ thể. TG-08. |
| Nhóm demo dùng repo như một ứng dụng duy nhất | CSV Dashboard và các phương thức thanh toán mô phỏng dễ làm phạm vi bị hiểu rộng. Môi trường setup Windows/WSL có đường chạy khác nhau. | Demo tập trung portal/VietQR và evidence. Chốt có giữ route starter trong cùng tiến trình production không. TG-07, TG-13, TG-14. |

## NEEDS PRODUCT DECISION

1. **Nguồn sự thật cho trạng thái khoản thu.** Giữ thông điệp “đã đối chiếu dữ kiện” nếu chưa có ledger, hoặc ký kết tích hợp xác nhận số tiền còn phải nộp, trạng thái và thời gian cập nhật. Chốt phạm vi thanh toán hộ và dữ liệu cần ẩn.
2. **Mức bằng chứng để ghép QR.** Chọn ID hóa đơn/tham chiếu ưu tiên; quy định fallback MSSV cộng số tiền cho trường nào; khi nào yêu cầu người dùng chọn một mã. Xác định xử lý ảnh minh họa và người gửi/cổng trung gian đã được công bố. Khi còn bất định, giữ YELLOW.
3. **Trạng thái ngoài phạm vi.** Chốt thêm trường `scope` tương thích API hay thay nhãn phía client. Thử các thông điệp với ca Wi-Fi, link bình thường, biểu mẫu và trang tin. Giữ quy tắc RED độc lập khi nguồn đối chứng ghi nhận mâu thuẫn.
4. **Phạm vi host official và thủ tục cập nhật.** Chỉ mở thêm domain, gateway path, phiên bản quy ước tham chiếu hoặc tài khoản khi có nguồn chứng minh phạm vi. Cần chủ sở hữu, thời hạn và phương án khi tài liệu unavailable. Kiểm tra nguồn công khai từ registry có thể hỗ trợ, nhưng không thay trạng thái khoản thu.
5. **Chính sách riêng tư và vận hành.** Chốt quyền truy cập server, dữ liệu tối thiểu, TTL log, consent phù hợp nếu có luồng AI, và xử lý starter SQLite khi deploy ngoài máy. Ưu tiên đo các kịch bản với dữ liệu tổng hợp trước khi cân nhắc dữ liệu thật.

Trước Hackathon, kiểm tra toolbar và các trang fixture tại máy trình bày. Sau Hackathon, ưu tiên bằng chứng ghép khoản, quyền riêng tư đầu vào và bộ nghiệm thu portal/email có thẩm quyền trước khi thêm kênh thanh toán hoặc mở phạm vi phát hành.
