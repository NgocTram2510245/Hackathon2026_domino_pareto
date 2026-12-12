# Báo cáo kiểm thử

## Python và demo

`.venv-official/bin/python -m pytest -q` chạy 294 bài kiểm thử, gồm 261 bài hiện có và 33 bài cho luồng mới. Bao phủ nhận diện ngữ cảnh, scope, đối chiếu tiền cố định, hai văn bản xung đột, trích bảng HTML, số trang PDF, API, cache, giới hạn và kiểm tra hostname, DNS và redirect. Cảnh báo môi trường duy nhất từ `Starlette TestClient` về việc dùng httpx.

Trên sáu yêu cầu demo giống nhau không kèm QR, chế độ tắt bước mới cho YELLOW ở cả sáu trường hợp, 1–2 ms/lượt. Chế độ bật cho 3–6 ms/lượt. Ca sai tiền chuyển RED với chênh lệch 1.000.000 VNĐ. Các ca khớp nhưng thiếu đích nhận, thiếu công văn, khác khóa, khác năm và thiếu số tín chỉ đều giữ YELLOW. Bài kiểm thử riêng dùng QR có đích khác cho RED dù công văn khớp. Dữ liệu toàn bộ ca trong phần này là mô phỏng.

Build Vite chạy thành công trong thư mục tạm bằng `npm install` và `npm run build`. `npm ci` trên lockfile gốc báo thiếu mục dependency tùy nền tảng. Smoke test Playwright trên Chrome đã cài nạp Extension MV3 vào hồ sơ tạm. Web App và popup đọc yêu cầu mô phỏng, dùng API đang chạy và render đúng mức thu, chênh lệch và số văn bản. Popup cũng quét QR sai đích và trả RED khi công văn vẫn khớp. Chạy lại bằng `node --test tests/official-payment-browser.cjs` với Playwright Core và Chromium. Có thể đặt `TRUSTGATE_BROWSER_EXECUTABLE` để dùng Chrome cài sẵn.

## Tài liệu thật

Chạy `GEMINI_API_KEY= .venv-official/bin/python -m eval.check_official_sources`. Truy vấn chạy gồm “thông báo học phí 2026-2027 học kỳ 1” và “học phí 2026-2027”. Nguồn gồm danh mục tài chính cộng năm tài liệu HTML/PDF. Sáu lượt HTTP 200, năm trích dẫn qua kiểm tra nguồn và đoạn đọc, 5.454 ms cho lượt đầu. Lượt thứ hai dùng cache 6/6, 630 ms. Cả hai trả YELLOW với `OFFICIAL_NOTICE_PARTIAL_MATCH`, sáu URL đạt giới hạn của lượt và 0 lần gọi Gemini.

| Tài liệu | Dữ liệu đã đọc | URL |
| --- | --- | --- |
| Hoàn thành nghĩa vụ nộp học phí học kỳ I năm học 2026–2027 | 49/TB-KHTC, 30/09/2026, học kỳ I, sinh viên đại học chính quy | [Trang phòng tài chính](https://fpo.hcmute.edu.vn/bai-viet/thong-bao-ve-viec-hoan-thanh-nghia-vu-nop-hoc-phi-hoc-ky-i-nam-hoc-2026-2027) |
| Công văn đính kèm 49/TB-KHTC | PDF trang 1, cùng học kỳ và đối tượng, thời gian thu công bố | [PDF gốc](https://www.hcmute.edu.vn/hcmute-website-bucket/uploads/fpo/document/2026/10/7ad0642c-3287-4521-b1dd-c3d8ee18c00a_49-Th-ng-b-o-V-v-ho-n-th-nh-ngh-a-v-h-c-ph-HK1-26.pdf) |
| Quy định về thu học phí năm học 2026–2027 | Năm học, bài đăng 30/07/2026 | [Quy định thu học phí](https://fpo.hcmute.edu.vn/bai-viet/quy-dinh-ve-thu-hoc-phi-nam-hoc-2026-2027) |
| Hoàn thành nghĩa vụ học phí các năm học 2023–2026 | Bài đăng 30/09/2026, phạm vi các năm học trước | [Thông báo các năm trước](https://fpo.hcmute.edu.vn/bai-viet/thong-bao-ve-viec-hoan-thanh-nghia-vu-nop-hoc-phi-nam-hoc-2023-2024-2024-2025-2025-2026) |
| Thực hiện Quy định chính sách học phí | Bài đăng 01/10/2026 về triển khai chính sách | [Thông báo thực hiện](https://fpo.hcmute.edu.vn/bai-viet/thong-bao-ve-viec-thuc-hien-quy-dinh-chinh-sach-hoc-phi) |

Phép thử riêng Gemini Google Search với model cấu hình `gemini-3.5-flash-lite` trả HTTP 429 `RESOURCE_EXHAUSTED`, 0 grounding chunk. Tìm kiếm live trong app dùng danh mục của trường. [Tài liệu Google Search grounding](https://ai.google.dev/gemini-api/docs/google-search)

Các số trên là số đo một lượt cold và một lượt warm cho một yêu cầu thật, cùng phép kiểm sáu fixture. Chưa có bộ ground truth đa trường để đo false GREEN, false RED và độ chính xác trên tập đại diện.
