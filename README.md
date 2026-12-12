# Hackathon HCMUTE 2026 — Đội Domino Pareto

Backend TrustGate cung cấp `POST /api/scan` để xác minh URL, văn bản học phí và ảnh VietQR. Xem [cách chạy demo và bàn giao DEV 3](docs/DEV_HANDOFF.md), [API contract](docs/api_contract.md) và [audit tích hợp](docs/INTEGRATION_AUDIT.md).

Khung nền tảng **Data-Centric Backend + AI Hybrid** (Python FastAPI + SQLite/SQLAlchemy + Pydantic + AI Cache/Offline Fallback + Frontend 3 tab Tailwind/Chart.js) cho đội 4 thành viên (**Tú · Uyên · Trâm · Linh**).

## Chạy nhanh 1-Click (Local Demo)
1. Bấm đúp **`run.bat`** (tự tạo `.venv`, cài thư viện trong `backend/requirements.txt`, chạy FastAPI và tự mở `http://localhost:8000`).
2. Xem tài liệu API OpenAPI tại **`http://localhost:8000/docs`**.
3. Trên giao diện web, bấm **"Nạp nhanh Bộ Dữ Liệu Demo (1-Click)"** để kiểm chứng toàn luồng:
   `CSV/JSON → Validate Pydantic (lọc dòng bẩn) → Chặn trùng (Idempotency) → SQLite Schema → Hybrid SQL/Rules + AI (Cache & Offline Fallback) → Dashboard & Audit Log`.

## Cấu hình Gemini API Key miễn phí (Tùy chọn)
* Lấy miễn phí (không cần thẻ tín dụng) tại **[aistudio.google.com/apikey](https://aistudio.google.com/apikey)** → dán vào `backend/.env` ở dòng `GEMINI_API_KEY=...`.
* Nếu để trống hoặc mất Wi-Fi hội trường, `backend/ai_service.py` **tự động chạy chế độ Offline Fallback** — không bao giờ crash demo.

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
