# API Contract (`docs/api_contract.md`)

> **Hướng dẫn (10:00–11:10):** Tú cập nhật đúng tên trường và JSON mẫu sau khi chốt bài toán lúc `10:00`, rồi push lên Git để Uyên (Frontend) và Trâm (AI/Eval) chạy song song không phải chờ nhau.

## Base URL
- Local Demo: `http://localhost:8000`
- Swagger OpenAPI tự động: `http://localhost:8000/docs`

## 5 Endpoints cốt lõi

### 1. `GET /health`
Kiểm tra server đang chạy.
```json
{ "status": "ok", "service": "hackathon-data-centric-backend" }
```

### 2. `POST /api/ingest/csv` (hoặc `POST /api/ingest/demo` · `POST /api/ingest`)
Nạp dữ liệu vào pipeline → Validate Pydantic (lọc dòng bẩn) → Chặn trùng `source_key` → Lưu SQLite → Hybrid Scoring + AI Enrichment (có Cache & Fallback).
```json
{
  "job_id": 1,
  "source_name": "sample_seed.csv",
  "status": "DONE",
  "total_rows": 9,
  "valid_rows": 6,
  "duplicate_rows": 1,
  "invalid_rows": 2,
  "errors": [
    { "row_index": 7, "source_key": "REC-003", "reason": "Bản ghi trùng source_key (đã chặn)" }
  ],
  "created_at": "2026-12-12T08:00:00Z"
}
```

### 3. `GET /api/dashboard/summary`
Trả KPI tổng hợp + số liệu vẽ biểu đồ Chart.js.
```json
{
  "total_items": 6,
  "high_risk_count": 2,
  "medium_risk_count": 2,
  "low_risk_count": 2,
  "avg_risk_score": 47.25,
  "total_jobs": 1,
  "total_rejected_or_dup_rows": 3,
  "by_category": { "Nhóm 1": 2, "Nhóm 2": 2, "Nhóm 3": 2 },
  "by_risk_level": { "HIGH": 2, "MEDIUM": 2, "LOW": 2 }
}
```

### 4. `GET /api/items?risk_level=&category=&limit=100`
Danh sách bản ghi đã chuẩn hóa, xếp theo `risk_score` giảm dần.

### 5. `GET /api/items/{id}` · `GET /api/jobs` · `GET /api/audit`
Xem chi tiết 1 bản ghi (bằng chứng Rules/SQL + giải thích AI + nguồn `gemini|cache|fallback`), lịch sử ingestion jobs và nhật ký kiểm toán (audit logs).
