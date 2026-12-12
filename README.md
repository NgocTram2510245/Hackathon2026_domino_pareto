# Hackathon HCMUTE 2026 — Đội Domino Pareto

Backend TrustGate cung cấp `POST /api/scan` để xác minh URL, văn bản học phí và ảnh VietQR. Xem [cách chạy demo và bàn giao DEV 3](docs/DEV_HANDOFF.md), [API contract](docs/api_contract.md) và [audit tích hợp](docs/INTEGRATION_AUDIT.md).

**TrustGate AI — Adaptive Evidence-Driven Payment Verification Harness** dùng cùng API và giao diện TrustGate. Xem [hướng dẫn demo Harness](docs/harness/DEMO_GUIDE.md), [kiến trúc](docs/harness/ARCHITECTURE.md) và [kiểm thử](docs/harness/TEST_REPORT.md).

Khung nền tảng **Data-Centric Backend + AI Hybrid** (Python FastAPI + SQLite/SQLAlchemy + Pydantic + AI Cache/Offline Fallback + Frontend 3 tab Tailwind/Chart.js) cho đội 4 thành viên (**Tú · Uyên · Trâm · Linh**).

## Chạy nhanh 1-Click (Local Demo)
1. Bấm đúp **`run.bat`** (tự tạo `.venv`, cài thư viện trong `backend/requirements.txt`, chạy FastAPI và tự mở `http://localhost:8000`).
2. Xem tài liệu API OpenAPI tại **`http://localhost:8000/docs`**.
3. Trên giao diện web, bấm **"Nạp nhanh Bộ Dữ Liệu Demo (1-Click)"** để kiểm chứng toàn luồng:
   `CSV/JSON → Validate Pydantic (lọc dòng bẩn) → Chặn trùng (Idempotency) → SQLite Schema → Hybrid SQL/Rules + AI (Cache & Offline Fallback) → Dashboard & Audit Log`.

## Cấu hình và kiểm tra Gemini (tùy chọn)

1. Tạo API key trong [Google AI Studio](https://aistudio.google.com/apikey).
2. Nếu chưa có `backend/.env`, sao chép `backend/.env.example` thành `backend/.env`. Điền khóa sau `GEMINI_API_KEY=`. Git bỏ qua file `.env` để khóa được lưu cục bộ.
3. Sau khi đã cài thư viện của dự án, chạy từ thư mục gốc repo.

   ```powershell
   .\.venv\Scripts\python.exe -m eval.check_gemini_live
   .\.venv\Scripts\python.exe -m eval.check_gemini_live --pipeline both
   ```

Bài kiểm tra dùng dữ liệu học phí mô phỏng. Kết quả `[PASS]` với `extraction_source=llm` xác nhận `/api/scan` đã dùng Gemini. Nếu khóa trống hoặc yêu cầu Gemini gặp lỗi, luồng quét dùng bộ trích xuất cục bộ và trả `extraction_source=fallback` khi có văn bản để phân tích.

Mặc định script kiểm tra pipeline Harness. Tùy chọn `--pipeline both` kiểm tra lần lượt baseline và Harness với một lượt gọi model cho mỗi pipeline. Response Harness có `harness.ai_analysis` để giải thích Gemini đã dùng, chưa cấu hình, chuyển về cục bộ hoặc được bỏ qua khi đã đủ dữ kiện. Popup và Web App trình bày trạng thái này cùng kết quả phân tích ngữ cảnh.

## Phân vùng thư mục chống xung đột Git (3 máy code)
* **Tú** (`feat/backend`): `backend/models.py`, `schemas.py`, `pipeline.py`, `main.py`, `docs/`, `tests/`
* **Uyên** (`feat/frontend`): `frontend/`
* **Trâm** (`feat/ai-eval`): `backend/ai_service.py`, `eval/`, `data/`, `README.md`
* **Linh** *(100% Web)*: gửi `.csv` / Slide / Brief qua Zalo & Google Drive (không cần cài Git).

## Kiểm thử & Đánh giá chỉ số G3 (cho Slide & CV)
```powershell
# Chạy unit test (clean, duplicate, invalid, AI cache)
.\.venv\Scripts\python.exe -m pytest -v

# Chạy đánh giá G3 (Accuracy, tỷ lệ chặn dữ liệu bẩn, độ trễ p95) → xuất eval/eval_report.md
.\.venv\Scripts\python.exe eval\eval.py
```
