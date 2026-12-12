"""
G3 Evaluation & Latency (p95) Benchmark Script.
Runs eval_ground_truth.csv through the pipeline, computes accuracy + dirty-data catch rate + p95 latency,
and writes eval/eval_report.md ready to paste into the Pitch Slide!
"""

from __future__ import annotations

import csv
import json
import statistics
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from backend.database import Base, get_db  # noqa: E402
from backend.main import app  # noqa: E402
from backend.pipeline import compute_rule_score  # noqa: E402
from backend.schemas import RawRecordInput  # noqa: E402

EVAL_CSV = ROOT_DIR / "data" / "eval_ground_truth.csv"
REPORT_MD = ROOT_DIR / "eval" / "eval_report.md"
REPORT_JSON = ROOT_DIR / "eval" / "eval_report.json"


def run_eval() -> dict:
    # Isolated in-memory SQLite DB so eval never pollutes demo app.db
    eval_db_path = ROOT_DIR / "eval" / "_eval_tmp.db"
    if eval_db_path.exists():
        eval_db_path.unlink()

    engine = create_engine(f"sqlite:///{eval_db_path.as_posix()}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    rows = list(csv.DictReader(EVAL_CSV.open("r", encoding="utf-8-sig")))
    payload_rows = [
        {k: r[k] for k in ("source_key", "title", "category", "metric_a", "metric_b", "raw_note")}
        for r in rows
    ]

    t0 = time.perf_counter()
    resp = client.post("/api/ingest", json={"source_name": "eval_ground_truth.csv", "records": payload_rows})
    ingest_ms = (time.perf_counter() - t0) * 1000
    assert resp.status_code == 200, resp.text
    job = resp.json()

    expected_valid = [r for r in rows if r["expected_status"] == "VALID"]
    expected_bad = [r for r in rows if r["expected_status"] in ("DUPLICATE", "INVALID")]

    # Accuracy on valid rows
    correct_level = 0
    for r in expected_valid:
        rec = RawRecordInput(
            source_key=r["source_key"],
            title=r["title"],
            category=r["category"],
            metric_a=float(r["metric_a"]),
            metric_b=float(r["metric_b"]),
            raw_note=r["raw_note"],
        )
        _, pred_level, _ = compute_rule_score(rec)
        if pred_level == r["expected_level"]:
            correct_level += 1

    accuracy_pct = round(100.0 * correct_level / max(1, len(expected_valid)), 2)
    caught_bad = job["duplicate_rows"] + job["invalid_rows"]
    bad_catch_pct = round(100.0 * caught_bad / max(1, len(expected_bad)), 2)

    # Benchmark p95 latency on dashboard summary API (30 calls)
    latencies_ms: list[float] = []
    for _ in range(30):
        s = time.perf_counter()
        r = client.get("/api/dashboard/summary")
        assert r.status_code == 200
        latencies_ms.append((time.perf_counter() - s) * 1000)

    latencies_ms.sort()
    avg_ms = round(statistics.mean(latencies_ms), 2)
    p95_ms = round(latencies_ms[int(0.95 * len(latencies_ms)) - 1], 2)

    metrics = {
        "total_eval_rows": len(rows),
        "valid_rows_processed": job["valid_rows"],
        "dirty_or_dup_expected": len(expected_bad),
        "dirty_or_dup_caught": caught_bad,
        "dirty_data_catch_rate_pct": bad_catch_pct,
        "classification_accuracy_pct": accuracy_pct,
        "batch_ingest_ms": round(ingest_ms, 2),
        "api_summary_avg_ms": avg_ms,
        "api_summary_p95_ms": p95_ms,
    }

    md = (
        "# Báo cáo Đánh giá Chỉ số G3 (Tự động xuất cho Slide & CV)\n\n"
        "| Chỉ số đo lường (G3) | Kết quả thực đo |\n"
        "|---|---:|\n"
        f"| Tổng số mẫu đánh giá (có nhãn chuẩn) | {metrics['total_eval_rows']} mẫu |\n"
        f"| Tỷ lệ chặn dữ liệu bẩn & trùng lặp | **{metrics['dirty_data_catch_rate_pct']}%** ({caught_bad}/{len(expected_bad)}) |\n"
        f"| Độ chính xác phân loại mức rủi ro (Accuracy) | **{metrics['classification_accuracy_pct']}%** ({correct_level}/{len(expected_valid)}) |\n"
        f"| Thời gian nạp & phân tích cả lô | {metrics['batch_ingest_ms']} ms |\n"
        f"| Độ trễ API Dashboard trung bình / **p95** (30 lượt) | {metrics['api_summary_avg_ms']} ms / **{metrics['api_summary_p95_ms']} ms** |\n"
    )
    REPORT_MD.write_text(md, encoding="utf-8")
    REPORT_JSON.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    app.dependency_overrides.clear()
    engine.dispose()
    if eval_db_path.exists():
        eval_db_path.unlink()

    print(md)
    return metrics


if __name__ == "__main__":
    run_eval()
