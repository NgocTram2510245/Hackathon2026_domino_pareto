# Báo cáo kiểm thử

**Ngày chạy** 12/12/2026, giờ Việt Nam. Windows, Node.js 26.14.0, npm 11.21.3, Chrome headless, Vite 6.4.6. Dependencies và lệnh kiểm thử chạy từ bản sao cục bộ trên ổ Windows do npm Windows gặp lỗi trên đường dẫn UNC của WSL. Mã nguồn và lockfile được bàn giao trong thư mục prototype của checkout.

| Test ID | Test case | Input | Expected output | Actual output | Status |
|---|---|---|---|---|---|
| B01 | Cài dependencies | `npm install` | Hoàn tất và tạo lockfile | Cài 110 gói phụ thuộc, exit 0, có `package-lock.json` | PASS |
| B02 | TypeScript | `npm run typecheck` | Exit 0 | Exit 0 | PASS |
| B03 | Production build | `npm run build` | Sinh HTML, CSS, JS | Vite sinh `dist/index.html` và bundles, exit 0 | PASS |
| B04 | Production preview | Chrome, loopback 5175, DEMO001, 1366 × 768 | Thẻ trường có thể chọn, QR và nút tạo lại cùng trong khung hình, deep link trả SPA HTML | Thấy thẻ trường và toàn bộ ảnh QR cùng nút tạo lại, deep link HTTP 200, header noindex | PASS |
| T01 | Fixture thụ hưởng | Hai file JSON | BIN tổng hợp và hai danh tính riêng | `000000`, `TEST-001` / `UNIVERSITY DEMO`, `TEST-002` / `DEMO RECIPIENT` | PASS |
| T02 | Validation, lỗi và loading | Trống, DEMO999 | Thông báo tương ứng và giữ route tra cứu | Có thông báo thiếu MSSV, trạng thái đang tra cứu và thông báo không tìm thấy; ô nhập được xóa | PASS |
| T03 | Routes và lọc trường | Deep links, route lạ, `ky thuat`, `zzz` | Bảo vệ route, báo không tìm thấy trang, lọc tên và báo rỗng | Cả ba deep link về tra cứu; route lạ có đường về cổng; bộ lọc hoạt động | PASS |
| T04 | Luồng kịch bản 1 | official + DEMO001 | QR khớp, 12.500.000 VND | Chrome ở hostname official; jsQR đọc `TEST001`, `UNIVERSITY DEMO`, 12500000 | PASS |
| T05 | Luồng kịch bản 2 | unverified + DEMO002 | QR khớp, 10.800.000 VND | Chrome ở hostname unverified; jsQR đọc `TEST001`, `UNIVERSITY DEMO`, 10800000 | PASS |
| T06 | Luồng kịch bản 3 | official + DEMO002 | QR lệch, 10.800.000 VND | Chrome ở hostname official; jsQR đọc `TEST002`, `DEMO RECIPIENT`, 10800000 | PASS |
| T07 | Luồng kịch bản 4 | unverified + DEMO001 | QR lệch, 12.500.000 VND | Chrome ở hostname unverified; jsQR đọc `TEST002`, `DEMO RECIPIENT`, 12500000 | PASS |
| T08 | Tạo lại QR và reset | DEMO002, tạo lại, quay lại, reset | Tham chiếu tăng và phiên về mặc định | Giải mã thấy `001 → 002`, về bước phương thức, reset về kịch bản 4 và DEMO001, route cũ yêu cầu tra cứu lại; storage rỗng | PASS |
| T09 | Hostname và robots | Ba hostname, `outside.invalid`, `outside.localhost`, `robots.txt` | Host hợp lệ 200, host ngoài danh sách 403, noindex | 200 / 403 đúng danh sách; header và robots.txt khớp | PASS |
| T10 | Desktop lớn | 1920 × 1080 | Cổng, tra cứu, QR trong bề ngang viewport | Không tràn ngang; ảnh QR hiển thị và Chrome đọc được ảnh PNG | PASS |
| T11 | Desktop trình chiếu | 1366 × 768 | Cổng, tra cứu, QR trong bề ngang viewport | Không tràn ngang; ảnh QR hiển thị và Chrome đọc được ảnh PNG | PASS |
| T12 | Điện thoại | 390 × 844 | Cổng, tra cứu, QR trong bề ngang viewport | Không tràn ngang; ảnh QR hiển thị và Chrome đọc được ảnh PNG | PASS |
| C01 | Parser dự án chính | 4 payload từ ảnh Chrome T04–T07 | TrustGate nhận VietQR động, CRC hợp lệ, đúng BIN, tài khoản và tiền | Cả 4 trả `DECODED`, `initiation_method=12`, `crc_valid=true`, BIN 000000 cùng tài khoản và tiền tương ứng | PASS |
| N01 | Lint | Lệnh lint | Có cấu hình nếu cần chạy | Prototype không cấu hình linter | NOT RUN |
| N02 | DNS hệ điều hành | Sửa hosts Windows hoặc macOS | Chrome phân giải qua hosts hệ điều hành | Ba hostname đã chạy qua resolver riêng của Chrome trong Playwright. File hosts hệ điều hành chưa được sửa và macOS chưa chạy | NOT RUN |
| N03 | Tích hợp browser extension | TrustGate extension và registry demo | Xác minh hai lớp và nêu trường lệch | Đã kiểm đến parser; extension và thay đổi registry thuộc giai đoạn tích hợp | NOT RUN |

**Tổng kết** 17 PASS, 0 FAIL, 3 NOT RUN; riêng Playwright đạt 12/12. Các giá trị ở T04–T07 lấy trực tiếp từ ảnh QR bằng jsQR. Kết quả parser ở C01 dùng file Python của repo chính và payload do trình duyệt giải mã. Không phát sinh thay đổi trong các file theo dõi của dự án chính.
