# TrustGate AI · Nghiệm thu demo

**GO cho demo nội bộ trên loopback bằng dữ liệu tổng hợp. NO-GO cho xác minh thanh toán thật.** Flow mô phỏng SV001 → VNPAY → QR → Extension → FastAPI → Web App đã chạy bằng Chromium. Kịch bản RED/YELLOW/GREEN qua HTTP và các trang demo do FastAPI phục vụ đã kiểm thử riêng. Chromium headless chạy bản extension tạm với quyền phục vụ thử. Thao tác toolbar thật cần chạy trước khi trình bày.

## Chuẩn bị

- [ ] Dùng nền tảng đúng với dependencies. Nếu checkout nằm trong WSL, dùng Python và Node Linux. Windows UNC và gói Rollup Linux không tương thích với Node Windows.
- [ ] Cài `backend/requirements.txt` trong venv đang dùng. Cài simulation bằng `npm ci` trong `university-payment-simulation/`. Chạy `npm run build` trước buổi demo.
- [ ] Đặt `TRUSTGATE_DATA_MODE=demo`, `TRUSTGATE_ENABLE_MOCKS=0`, `GEMINI_API_KEY` trống. Đặt `TRUSTGATE_ALLOWED_ORIGINS` gồm origin Web App và origin extension cụ thể theo `run_demo.bat`. Demo VietQR động dùng registry tổng hợp.
- [ ] Khởi động `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log`; mở `http://127.0.0.1:8000/api/health` và `http://127.0.0.1:8000/demo/`. Windows checkout cục bộ có thể dùng `run_demo.bat`.
- [ ] Trong thư mục simulation, chạy `npm run dev`, mở `http://127.0.0.1:5173`. Không dùng tài khoản, MSSV, giao dịch hoặc email thật.
- [ ] Trong `chrome://extensions`, bật Developer mode, Load unpacked từ `extension/` hoặc Reload. Giữ server API ở `127.0.0.1:8000` cho bản extension thông thường.
- [ ] Nếu chạy automation, thêm `playwright-core` và Chromium trong môi trường kiểm thử. Chạy `node --test tests/qr-browser.cjs`. `TRUSTGATE_BROWSER_API` đổi cổng trong bản thử tạm, `TRUSTGATE_SIMULATION_URL` đổi URL portal. Để tránh phụ thuộc Internet khi demo, chuẩn bị đầy đủ dependency trước.

## Kịch bản trình bày

1. **Luồng sử dụng thực tế bằng mô phỏng.** Tra `SV001`, chọn VNPAY, sang màn hình mã QR, mở extension từ toolbar và chọn quét. Chỉ ra mã đã đọc, mức bằng chứng và nhãn dữ liệu mô phỏng. Mở chi tiết và đối chiếu kết luận với popup. Trên URL Vite `127.0.0.1`, domain không có trong registry demo nên có thể nhận YELLOW cho ngữ cảnh.
2. **Đủ bằng chứng theo phạm vi.** Mở trang `valid.html` từ danh sách `/demo/` bằng đúng hostname fixture `school.localhost:8000`. Kỳ vọng GREEN với đích khớp nguồn tổng hợp. Trình bày cụ thể những trường đã đối chiếu.
3. **Mâu thuẫn đích nhận.** Mở `qr-mismatch.html` từ menu demo. Kỳ vọng RED và chỉ ra tài khoản khác trong QR của cùng khoản. Dùng `fake-domain.html` cho ca tên miền tổng hợp có nguồn ghi nhận.
4. **Thiếu bằng chứng và lỗi thao tác.** Mở `unknown.html`, thử URL-only và quét lại sau đổi ảnh. Nếu không đọc được ảnh, thử **Chọn ảnh QR**. Nếu server tắt, phải thấy lỗi kết nối riêng. Bật lại server trước khi chuyển ca.
5. **Nền tảng email thử nghiệm.** Nếu có tài khoản thử được phép, mở một email có ảnh QR tổng hợp và đưa toàn mã vào viewport. Quét từ toolbar, đối chiếu với fixture banner và thử hai mã trong cùng thư. Ghi kết quả theo trình duyệt và tài khoản test. Giữ nội dung riêng tư ngoài phép đo.

## Các phạm vi đã kiểm

| Hạng mục | Trạng thái và giới hạn |
| --- | --- |
| FastAPI, QR tĩnh/động và bằng chứng | Đã kiểm tra 20 HTTP thật trên năm fixture, 219 ca Python và 32 ca eval. |
| Popup/Web App | Đã chạy automation Chromium, gồm đúng một response cho chi tiết, nhiều mã, fallback ảnh và offline. |
| Portal VNPAY | Luồng React và mã tổng hợp hoạt động. Phương thức khác không có luồng checkout tương ứng. |
| QR động official | Tắt mặc định, chưa có registry tài khoản official và chưa tích hợp sổ hóa đơn hoặc thời hạn. |
| Gmail thật và dịch vụ khác | Chưa nghiệm thu. Dùng scenario mock để trình bày ảnh tải muộn và cross-origin. |
| Gemini và nguồn official | Demo đã chạy với fallback và dữ liệu tổng hợp. Chưa xác minh chất lượng hoặc độ trễ live. |

Nếu thao tác toolbar thật, mở chi tiết hoặc ba trang chuẩn không đạt trong buổi chạy thử, chuyển về Web App với fixture đã chuẩn bị hoặc hạ phạm vi demo. Công khai kết quả theo nguồn bằng chứng của lượt chạy.
