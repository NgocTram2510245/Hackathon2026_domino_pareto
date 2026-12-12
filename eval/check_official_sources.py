"""Run the real official scan twice and report grounded source outcomes."""

import json
import os

from fastapi.testclient import TestClient

from backend.main import app


def main():
    os.environ.update(TRUSTGATE_DATA_MODE="official", HARNESS_ENABLED="1",
                      OFFICIAL_SOURCE_VERIFICATION_ENABLED="1", OFFICIAL_LIVE_SEARCH_ENABLED="1")
    page = ("Trường Đại học Công nghệ Kỹ thuật Thành phố Hồ Chí Minh yêu cầu sinh viên chính quy "
            "đóng học phí học kỳ I năm học 2026–2027. Số tiền 8.500.000 VNĐ.")
    results = []
    with TestClient(app) as client:
        for _ in range(2):
            response = client.post("/api/scan", json={"source": "web", "page_text": page})
            response.raise_for_status()
            body = response.json()
            obligation = body["obligation_verification"]
            results.append({
                "http": response.status_code, "risk": body["status"],
                "milliseconds": body["processing_time_ms"], "gemini_calls": body["harness"]["llm_calls"],
                "status": obligation["status"], "queries": obligation["search_queries"],
                "sources": obligation["sources_checked"], "limitations": obligation["limitations"],
                "citations": [
                    {"title": item["title"], "page": item["page_number"], "number": item["document_number"],
                     "issued": item["published_at"], "url": item["source_url"],
                     "fields": [evidence["field"] for evidence in item["evidence_spans"]]}
                    for item in obligation["official_citations"]
                ],
            })
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0 if any(item["citations"] for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
