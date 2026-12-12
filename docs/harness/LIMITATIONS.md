# Giới hạn

- Phiên bản Chrome cài dạng unpacked, dùng API TrustGate AI trên loopback. Chưa phát hành Chrome Web Store hoặc cấu hình API từ xa. Tiện ích cần reload sau khi thay tệp của bản unpacked.
- Chưa kiểm thử tài khoản Gmail thật hoặc thao tác cấp quyền bằng nút toolbar trên Chrome người dùng. Bộ kiểm thử Chromium chạy với extension tạm thời được cấp quyền thử nghiệm và fixture Gmail cục bộ.
- Trình duyệt có thể cần người dùng thu gọn các thư khác trong thread, đưa QR vào vùng hiển thị hoặc chọn ảnh gốc. QR khuất, chất lượng thấp hoặc dùng định dạng ngoài phạm vi có thể chưa được đọc.
- Registry chính thức có phạm vi theo từng trường, kênh, tài khoản, thời hạn và tài liệu đã đăng ký. TrustGate AI không truy vấn được tên chủ tài khoản từ ngân hàng. Dữ liệu demo dùng đích tổng hợp và tách riêng.
- Một lượt GREEN cho biết dữ kiện trong phạm vi kiểm tra đang khớp. Người dùng vẫn xác nhận thanh toán trong ứng dụng của mình. Guardian nhắc kiểm tra trong tài liệu đã được cấp quyền, không can thiệp thao tác hoặc giao dịch bên ngoài trình duyệt.
- Journey cần người dùng mở phiên theo dõi và quét những trang có ngữ cảnh nhận diện được. Hiện đối chiếu số tiền VND và các định danh có sẵn. Đối chiếu phương thức hoặc gateway qua mọi website cần cấu hình thêm cho từng cổng, và chuyển origin chỉ hoạt động khi scope có trong registry.
- Journey giữ trong RAM của một tiến trình API và Chrome session storage. Khi API restart hoặc dùng nhiều worker không chia sẻ memory, phiên có thể không tiếp tục. Các tool đang chạy có thể kết thúc sau hạn trả API trong số lượng worker giới hạn.
- So sánh baseline là mẫu fixture chọn trước. Chưa có thống kê ngoài thực tế cho Gmail, thời gian qua Internet, false positive hoặc false negative trên nhiều trường.
