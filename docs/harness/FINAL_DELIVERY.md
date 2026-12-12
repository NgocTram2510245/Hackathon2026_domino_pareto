# Bàn giao TrustGate AI Chrome Extension 0.3.0

Gói bàn giao là `dist/trustgate-ai-chrome-extension-0.3.0.zip`. Giải nén và nạp thư mục chứa `manifest.json` qua **Load unpacked** trong Chrome. Mã nguồn để nạp trực tiếp nằm ở `extension/`. SHA-256 của gói là `8B3BBC9DA795812A370D4A5A9A7C3A741BBBD771A29699C6CE5D5B791D4297E3`.

Popup và Web App hiển thị mục **TrustGate AI đã phân tích được gì?** ngay dưới kết luận, gồm bên được nêu trong yêu cầu, học phí, hành động, phương thức, số tiền, tài khoản và ngân hàng trong nội dung. Các dữ kiện đọc từ QR, kết quả ghép khoản và mức độ đối chứng đích nhận có nhãn riêng. UI ghi rõ dùng Gemini hay quy tắc cục bộ, đánh dấu trường chưa xác định và giữ các định danh cá nhân đã ẩn theo response API.

## A. Git

Nhánh `harness-version` tạo từ `f868ef1e93dbb1269361b0d55fb9a4f214457116`, đã fast-forward đến bản main mới `8fcef82` trước khi hoàn tất bản 0.3.0. Mã tập trung ở `backend/`, `extension/`, `frontend/`, cổng mô phỏng, suite test và `docs/harness/`. ZIP ở thư mục phân phối được Git bỏ qua.

## B. Kiến trúc

API cũ chạy các bước cố định. API hiện gọi Harness để chọn các bước từ QR, nội dung, registry, Gemini, rồi chuyển tới core đã có. Logic bằng chứng, phân loại rủi ro, parser và cơ chế handoff UI được nối qua cùng `/api/scan`. [Kiến trúc](ARCHITECTURE.md)

## C. Tính năng

Adaptive routing, trạng thái scan, timeout/retry, evidence, ràng buộc QR, trace, API và hai giao diện đã được tích hợp. Journey hỗ trợ quét theo tab, TTL, xóa và đối chiếu trường học phí. Guardian là lời nhắc trong document hiện tại. Phạm vi hỗ trợ theo từng trình duyệt, nguồn và cổng được ghi trong báo cáo triển khai. [Báo cáo triển khai](IMPLEMENTATION_REPORT.md)

## D. Sửa lỗi

Tách vùng thư khi scan và recovery; bỏ lựa chọn mặc định mã đầu tiên khi nhiều QR; kiểm tra VietQR bằng cùng parser cho raw và ảnh; tách tên quan sát khỏi cặp BIN/tài khoản đã đối chứng. Bổ sung phát hiện thay đổi học phí và khóa nguồn bằng chứng theo provenance. [Audit](AUDIT_REPORT.md)

## E. Kiểm thử

261 PASS bằng pytest gồm HTTP contract. Bản 0.3.0 đạt 22 PASS trên Chromium theo Node, gồm suite cha và 21 ca con. Build Vite thành công. `python -m eval.check_gemini_live --pipeline both` chạy Gemini thật trên cả baseline và Harness, cùng nhận diện đúng ngân hàng, luồng chuyển khoản và trả RED cho fixture đối chiếu. Gmail thật và toolbar Chrome cấp quyền thủ công chưa được kiểm thử. [Báo cáo kiểm thử](TEST_REPORT.md)

## F. Hiệu năng

Trên 10 fixture và 55 request mỗi chế độ, kết luận đúng kỳ vọng tăng từ 8 lên 10; số false GREEN từ 1 xuống 0. Median TestClient baseline/Harness ở lượt đo 0.3.0 là 5,93/5,11 ms. Đây là dữ liệu fixture, chưa đủ để suy rộng sang Gmail hoặc các trường thật. [So sánh baseline](BASELINE_COMPARISON.md)

## G. Cách chạy

API và Web App cùng chạy bằng `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`. Cổng mô phỏng chạy từ thư mục riêng với `npm run dev`. Mở Chrome, chọn **Load unpacked** và trỏ đến thư mục `extension/` hoặc thư mục ZIP đã giải nén. Kiểm thử bằng `python -m pytest tests tests/contract/scan_http.py -q` và `node --test tests/qr-browser.cjs` sau khi cấu hình Chromium và Playwright. [Lệnh và thiết lập đầy đủ](DEMO_GUIDE.md)

## H. Demo

Dùng `http://demo-ute.localhost:5173` với MSSV giả lập `SV001`. Chọn VNPAY, đến trang QR và quét bằng TrustGate AI. Menu cổng cho phép đổi đích nhận, đổi hóa đơn giữa các bước, đánh dấu QR minh họa và mô phỏng QR cần fallback từ viewport. [Kịch bản](DEMO_GUIDE.md)

## I. Giới hạn

Tiện ích cần API cục bộ. Phiên hành trình giữ trong bộ nhớ một tiến trình. Hỗ trợ Gmail đã kiểm tra bằng fixture. Tính năng tra tên chủ tài khoản ngân hàng và phát hành qua Chrome Web Store còn ngoài bản bàn giao. [Giới hạn](LIMITATIONS.md)

## J. Kết luận

Bản unpacked có thể dùng cho demo hackathon trên Chromium với API và registry demo. Trước demo trên Chrome người dùng, kiểm tra toolbar trên Chrome và vị trí viewport của mã được trình chiếu. Trường hợp Gmail thật cần một lượt kiểm tra riêng bằng thư thử nghiệm có quyền truy cập.
