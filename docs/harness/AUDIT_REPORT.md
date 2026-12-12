# Audit trước khi tích hợp Harness

Baseline `f868ef1e93dbb1269361b0d55fb9a4f214457116` trên `main` cùng commit với `origin/main`. Working tree sạch, gồm cả index và tệp chưa theo dõi. Các nhánh liên quan gồm `dev1/backend` tại `0589258`, `feat/web-extension` tại `661d6ef`, `origin/feat/sim-integration` tại `4b7ebb1` và `codex/qr-verification` tại `7bd8d0e`. Lịch sử của main cho thấy phần trích xuất Gemini, đọc QR từ viewport và giao diện mô phỏng đã được tích hợp. Harness bắt đầu trên nhánh mới `harness-version` từ baseline đó.

## Entry point và phần tái sử dụng

| Thành phần | Baseline | Mở rộng |
| --- | --- | --- |
| DEV1 `backend/main.py`, `schemas.py`, `scan_privacy.py` | FastAPI và Pydantic, giữ URL, text, ảnh hoặc raw QR, trả checks và evidence đã lọc | Điều phối tại `/api/scan`, giới hạn tổng request, trường tùy chọn |
| DEV1 `ai_extractor.py`, `llm_provider.py` | Regex, Gemini structured output, corpus tối thiểu hóa, đối chiếu trích dẫn | Cục bộ trước, gọi model theo dữ liệu còn thiếu, lỗi và retry hữu hạn |
| DEV2 `qr_decoder.py`, `vietqr_parser.py` | OpenCV nhiều tỷ lệ, phân loại URL/EMVCo, parser VietQR tĩnh và động dùng chung | Bổ sung provenance cho tên người nhận, kiểm tra nhiều ứng viên được gửi lên |
| DEV2 `verification.py`, `verifier.py`, `evidence_manager.py` | Kiểm tra bắt buộc, policy scope, bằng chứng có ID, quyết định deterministic | Nhận registry theo scan, bổ sung đích ghi trong văn bản, bằng chứng hành trình |
| `knowledge_base.py`, `official_guidance.py`, `data/` | Danh mục demo/official tách, TTL cache tài liệu chính thức, policy và nguồn có thời hạn | Hạn thời gian gọi đọc nguồn trong Harness, danh mục lỗi dẫn tới hạn chế xác minh |
| DEV3 `extension/`, `frontend/` | MV3 quét thủ công, jsQR và capture/worker, Web App nhận lại kết quả đã xử lý qua handoff | Phạm vi từng thư, trạng thái phục hồi, Agent Activity, hành trình, nhắc cục bộ |
| `university-payment-simulation/`, `demo/` | React/Vite, các fixture CRC hợp lệ với BIN mô phỏng, flow SV → VNPAY → QR | Các kịch bản đổi đích/hóa đơn, loại QR minh họa, khung ảnh recovery |
| `tests/`, `eval/` | Pytest, contract HTTP, fixtures dùng chung, Chromium test extension | Thêm unit/API/browser và so sánh hai đường gọi API |

Ingestion starter (`pipeline.py`, `models.py`, `database.py`) có luồng SQLite riêng. Scan hiện tại dùng registry tệp và dữ liệu request, nên không cần nối bộ lưu hồ sơ ingestion vào Harness.

## Các vấn đề kiểm tra

- **A — Gmail.** Baseline đã sửa lỗi chọn đúng một ảnh từ DOM và có worker chụp viewport qua `activeTab`. Lỗi còn thấy khi audit là extractor dùng vùng `main` chung và DOM/capture tìm QR cả viewport nên có thể ghép ảnh từ vùng khác. Scope mới dùng một vùng nội dung thư hiển thị và cắt bitmap cục bộ quanh vùng đó. Gmail thật cần xác nhận với giao diện đang triển khai.
- **B — Thiếu tên chủ tài khoản.** Parser baseline đã lấy BIN và tài khoản từ tag 38. Tên hiển thị có thể đến từ văn bản trang. Tách trạng thái quan sát tên khỏi trạng thái xác thực đích bằng registry. VietQR không có tên vẫn qua cùng bộ kiểm tra đích.
- **C — Ghép nhầm QR.** Baseline đã có phát hiện câu phủ định/minh họa và truyền trạng thái `MULTIPLE`. Baseline bỏ toàn bộ payload khi có nhiều mã. Harness hỗ trợ loại ứng viên có nhãn loại trừ rõ ràng rồi kiểm tra ngữ cảnh tổng thể.
- **D — DEV1/DEV2.** Giá trị wire là `qr.account`, `qr.type`, `qr.initiation_method`; định danh và số tiền dùng cùng parser/core cho raw hoặc ảnh. Official có flag `TRUSTGATE_ENABLE_DYNAMIC_QR`; core nhận policy đó từ API và demo bật sẵn. Cấu hình tắt tạo `DYNAMIC_DISABLED`, QR có tag 01 ngoài 11/12 tạo `UNSUPPORTED_INITIATION`.
- **E — Hành trình.** Baseline chỉ so trang hiện tại với QR. Các input read-only của cổng mô phỏng được loại khỏi scan, nên thêm tóm tắt học phí hiển thị làm nguồn quan sát và opt-in để liên kết theo tab.

## Kiểm thử baseline

`python -m pytest tests tests/contract/scan_http.py -q` đạt **231 PASS**, 0 FAIL và 0 SKIP trong 9,02 giây. Starlette cảnh báo về cách TestClient dùng httpx. Extension có suite Chromium và các fixture ảnh mô phỏng, được chạy trong giai đoạn xác minh triển khai.
