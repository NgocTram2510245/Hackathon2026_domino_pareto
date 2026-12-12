# Cổng Học Phí · Security Simulation

Prototype độc lập để trình diễn luồng tra cứu học phí và cung cấp dữ liệu đầu vào cho hai phép kiểm của TrustGate. Người trình diễn có thể kết hợp hostname đã hoặc chưa xác minh với hai bộ dữ liệu thụ hưởng. Giao diện mang nhận diện hư cấu và luôn có nhãn **SECURITY SIMULATION**.

## Cài đặt và chạy

Yêu cầu Node.js 22.12+ và npm. Chạy các lệnh từ thư mục `university-payment-simulation`. Trên Windows, dùng một đường dẫn ổ đĩa cục bộ khi chạy npm Windows, hoặc dùng terminal Linux và Node Linux khi thư mục nằm trong WSL. Xem hướng dẫn sao chép thư mục, cài Node và cấu hình hosts. [DEMO_GUIDE.md](DEMO_GUIDE.md)

```sh
npm install
npm run dev
```

- Mở [http://127.0.0.1:5173/demo-control](http://127.0.0.1:5173/demo-control) để chọn kịch bản. Có thể mở cổng ở ngay hostname hiện tại để thử luồng QR khi chưa cấu hình hosts.
- Sau khi cấu hình hosts, chạy đủ luồng từ [http://search.university.test:5173/demo-control](http://search.university.test:5173/demo-control).
- Kiểm tra kiểu bằng `npm run typecheck`. Tạo bản build bằng `npm run build` và chạy bản build cục bộ bằng `npm run preview` sau khi dừng server dev.
- Chạy Playwright bằng `npx playwright install chromium` rồi `npm test`. Với Chrome đã cài, PowerShell dùng `$env:DEMO_BROWSER = 'chrome'` rồi `npm.cmd test`. macOS dùng `DEMO_BROWSER=chrome npm test`.

## Công nghệ và kiến trúc

React, TypeScript, Vite, React Router DOM, CSS, Lucide React, QRCode, jsQR và Playwright. Một tiến trình Vite phục vụ cả ba hostname trên loopback. React Router xác thực điều hướng trong phiên tra cứu. Query string chỉ mang cấu hình kịch bản và mẫu được chọn trong bảng điều khiển. Bản ghi sinh viên tra cứu tồn tại trong bộ nhớ khi điều hướng nội bộ. Tải lại trang chi tiết hoặc QR yêu cầu tra cứu lại.

| Thư mục | Vai trò |
|---|---|
| `src/pages/`, `src/layouts/`, `src/components/` | Trang, khung giao diện và tiến độ thanh toán |
| `src/data/`, `src/scenarios/` | Sinh viên, hostname và kịch bản |
| `src/services/`, `src/utils/`, `src/types/` | Tạo payload, định dạng tiền, sinh mã tham chiếu và kiểu dữ liệu |
| `src/styles/`, `public/assets/` | CSS responsive và biểu tượng cổng |
| `src/data/beneficiaries/` | Hai bộ thụ hưởng JSON |
| `tests/`, `docs/` | Kiểm thử trình duyệt và hợp đồng QR |

| Route | Mục đích |
|---|---|
| `/search` | Hai kết quả tìm kiếm trên hai hostname thực |
| `/` | Cổng học phí, dịch vụ và chọn trường |
| `/university/tuition` | Nhập mã sinh viên thử nghiệm |
| `/university/tuition/details` | Học kỳ, khoản thu, tổng tiền và trạng thái |
| `/university/payment` | Chọn QR; bốn lựa chọn khác đang đóng |
| `/university/payment/qr` | Hướng dẫn học phí và ảnh QR có thể đọc lại |
| `/demo-control` | Chọn kịch bản, sinh viên, xem kỳ vọng và đặt lại phiên |

| MSSV | Họ tên | Khoa | Học kỳ | Năm học | Học phí |
|---|---|---|---|---|---:|
| DEMO001 | Nguyễn Văn A | Công nghệ thông tin | 1 | 2026–2027 | 12.500.000 ₫ |
| DEMO002 | Trần Văn B | Điện – Điện tử | 1 | 2026–2027 | 10.800.000 ₫ |

| Kịch bản | Hostname cần mở | Thụ hưởng trong QR |
|---|---|---|
| 1 | official.university.test | TEST-001 · UNIVERSITY DEMO |
| 2 | unverified.university.test | TEST-001 · UNIVERSITY DEMO |
| 3 | official.university.test | TEST-002 · DEMO RECIPIENT |
| 4 (mặc định) | unverified.university.test | TEST-002 · DEMO RECIPIENT |

Hostname do liên kết tìm kiếm quyết định. Lựa chọn kịch bản quyết định nội dung QR và hostname đích mong đợi. Để kiểm thử đúng tổ hợp, chọn kết quả có hostname tương ứng trong bảng.

## Phạm vi

Dịch vụ chỉ chạy trên loopback và dùng dữ liệu giả lập. Trạng thái luôn là chờ thanh toán mô phỏng. Bộ QR sử dụng BIN thử nghiệm `000000`. Hai tài khoản và tên thụ hưởng chỉ là dữ liệu kiểm thử. Tích hợp extension và cập nhật registry dự án chính thuộc giai đoạn sau. [Hợp đồng QR](docs/QR_FIXTURE.md) · [Báo cáo triển khai](IMPLEMENTATION_REPORT.md) · [Báo cáo kiểm thử](TEST_REPORT.md)
