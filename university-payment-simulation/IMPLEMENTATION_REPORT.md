# Báo cáo triển khai

| STT | Module | File liên quan | Nội dung đã triển khai | Trạng thái | Ghi chú |
|---:|---|---|---|---|---|
| 1 | Khởi động độc lập | `package.json`, `vite.config.ts` | React/Vite, TypeScript, dev và preview loopback | COMPLETED | Một server, cổng mặc định 5173 |
| 2 | Tìm kiếm | `src/pages/Demo.tsx` | Hai kết quả cố định, link đến hostname thực | COMPLETED | Nội dung giả lập |
| 3 | Cổng học phí | `src/pages/Portal.tsx`, `src/layouts/Shell.tsx` | Nhận diện riêng, banner, dịch vụ, lọc trường, footer | COMPLETED | Chỉ trường kỹ thuật mở tra cứu |
| 4 | Tra cứu và học phí | `src/pages/Tuition.tsx`, `src/data/students.json` | Validation, loading, lỗi, hai sinh viên, khoản thu và trạng thái | COMPLETED | Tra cứu trong bộ nhớ |
| 5 | Chọn phương thức | `src/pages/Payment.tsx` | Điều hướng QR và bốn dòng phương thức đang đóng | COMPLETED | Mỗi phương thức có nhãn trạng thái |
| 6 | Thanh toán QR | `src/pages/Payment.tsx`, `src/services/qr.ts`, `src/data/beneficiaries/` | Hai fixture, ảnh QR động, thông tin công bố và tạo lại mã | COMPLETED | BIN tổng hợp 000000 |
| 7 | Điều khiển demo | `src/pages/Demo.tsx`, `src/scenarios/demo.ts`, `src/App.tsx` | Bốn kịch bản, mẫu gợi ý, kỳ vọng riêng, reset và route guard | COMPLETED | Kịch bản 4 mặc định |
| 8 | Giới hạn truy cập và lập chỉ mục | `vite.config.ts`, `index.html`, `public/robots.txt` | Loopback, allowlist ba miền, robots meta/header và robots.txt | COMPLETED | Thiết lập hosts theo máy |
| 9 | Responsive | `src/styles/app.css`, `src/components/ui.tsx` | Responsive, tiến độ, hover, focus, reduced motion | COMPLETED | Bố cục cho desktop và di động |
| 10 | Kiểm thử | `playwright.config.ts`, `tests/demo.spec.ts`, `TEST_REPORT.md` | Bộ kiểm thử tự động, giải mã bằng jsQR, xác nhận Host header | COMPLETED | Kết quả xem báo cáo test |
| 11 | Bàn giao | `README.md`, `DEMO_GUIDE.md`, `docs/QR_FIXTURE.md` | Windows/macOS, hướng dẫn người trình diễn, script 80 giây, hợp đồng tích hợp | COMPLETED | Tài liệu tiếng Việt |
| 12 | Fixture lỗi tùy chọn | — | QR lỗi payload, lỗi đọc, thụ hưởng lạ, lệch tiền và lệch ngân hàng | NOT IMPLEMENTED | Phạm vi tùy chọn |
| 13 | Tích hợp TrustGate extension | `docs/QR_FIXTURE.md` | Các bước chuẩn bị adapter và registry | NOT IMPLEMENTED | Ngoài phạm vi prototype |

## Quyết định và giả định

- Đọc README và các module TrustGate liên quan ở checkout hiện tại. Prototype là thư mục npm độc lập, có Vite config, lockfile, test và tài liệu riêng.
- Kịch bản và mẫu điều khiển đi qua query string để giữ cấu hình khi Chrome chuyển origin. Chuỗi MSSV nhập tại màn tra cứu chỉ dùng để đối chiếu bộ dữ liệu cục bộ. Sau khi submit, ô nhập được xóa. Kết quả tra cứu lưu trong state của phiên hiện tại.
- Nội dung hiển thị ở phần hướng dẫn là tài khoản công bố. Ảnh QR là dữ liệu thụ hưởng cần đối chiếu. Khác biệt giữa hai nguồn xuất hiện trong hai kịch bản lệch.
- Fixture dùng `TEST-001` / `TEST-002` theo yêu cầu. Dạng `TEST001` / `TEST002` trong trường tài khoản VietQR phù hợp validator hiện có; metadata thử nghiệm giữ nguyên dấu gạch và mã ngân hàng.
- Hai fixture thụ hưởng nằm tại `src/data/beneficiaries/` để Vite import JSON trực tiếp lúc build. Các trang tìm kiếm và điều khiển chia sẻ `Demo.tsx`. Tra cứu và kết quả học phí chia sẻ `Tuition.tsx`, còn các bước thanh toán chia sẻ `Payment.tsx` và tiện ích tại `src/utils/payment.ts`.

## Giới hạn và tích hợp

Hostname đã xác minh là kỳ vọng của registry demo. Để nghiệm thu extension, cấu hình registry và quyền truy cập các hostname trên môi trường tích hợp, kiểm tra lựa chọn ảnh PNG, nhận diện alias, ghép học phí và đối chiếu tài khoản. Parser hiện tại trả BIN và tài khoản nhưng chưa trả tên thụ hưởng. Các trường wire và việc cần làm nằm trong [QR_FIXTURE.md](docs/QR_FIXTURE.md).
