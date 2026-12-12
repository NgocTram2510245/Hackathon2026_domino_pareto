# Hợp đồng fixture QR

`src/services/qr.ts` tạo hình PNG cục bộ từ trường dữ liệu của học phí và fixture JSON. Nguồn kiểm tra định dạng là các file `backend/qr_decoder.py`, `backend/vietqr_parser.py`, `backend/verifier.py`, `data/demo_universities.json` và `docs/api_contract.md` của dự án chính. TrustGate nhận ảnh PNG hoặc JPEG và phân loại VietQR/URL. Fixture chọn nhánh VietQR động, cùng BIN giả lập `000000` đã có trong dữ liệu demo của repo.

| Trường TLV | Ví dụ kịch bản 4, DEMO001 | Ý nghĩa |
|---|---|---|
| 01 | 12 | Mã động |
| 38.00 / 38.02 | A000000727 / QRIBFTTA | Định danh định dạng parser nhận |
| 38.01.00 | 000000 | BIN tổng hợp |
| 38.01.01 | TEST002 | Tài khoản dạng chữ và số để parser nhận |
| 53 / 58 | 704 / VN | VND và Việt Nam |
| 54 | 12500000 | Số tiền từ danh sách khoản thu |
| 59 | DEMO RECIPIENT | Tên dạng thô, parser TrustGate hiện tại chưa trả trường này |
| 62.01 | INV-DEMO001 | Mã hóa đơn |
| 62.05 | FEE-DEMO001-001 | Mã tham chiếu; tạo lại QR tăng đuôi mã |
| 62.08 | TUITION DEMO001 | Nội dung thử nghiệm |
| 80.00–03 | SECURITY SIMULATION, university-demo, DEMO_BANK_A, TEST-002 | Metadata riêng, gồm mã tài khoản có dấu gạch để công cụ thử nghiệm đọc lại |
| 63 | CRC-16/CCITT-FALSE | Giá trị tính trên chuỗi qua ký tự cuối của `6304` |

QR có BIN tổng hợp và mã tài khoản fixture. Cổng dùng dữ liệu công bố từ `trusted-beneficiary.json` trong mọi kịch bản. Đối chiếu tài khoản công bố `TEST001` với ảnh giải mã thành `TEST001` hoặc `TEST002` là một cách xác định kết quả lớp 2. Ảnh có selector `#payment-qr` và alt tiếng Việt. CSS giữ quiet zone vốn có từ bộ tạo QR.
 
Khi tích hợp, đăng ký hostname chính thức, alias “Trường Đại học Kỹ thuật Mẫu”, cặp `000000/TEST001` và quy tắc mã tham chiếu cho tổ chức tương ứng trong registry **demo**. Nhận diện `unverified.university.test` là hostname chưa biết hoặc gắn fixture mạo danh nếu muốn thử nhánh đó. Bên tích hợp cần chọn đúng nguồn claim tài khoản dạng VietQR để so với parser. Tên thụ hưởng ở tag 59 cần adapter hoặc trường parser mới nếu extension phải giải thích chênh lệch tên. Màu verdict tổng thể còn phụ thuộc nhận diện tổ chức, ghép khoản và bằng chứng registry.
