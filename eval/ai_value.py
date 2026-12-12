"""Đo riêng giá trị của Gemini trên câu tiếng Việt diễn đạt tự nhiên.

Mỗi ca trong eval/ai_value_cases.json được gửi qua đúng POST /api/scan hai lần:
  1. Chỉ regex: lời gọi Gemini trả về "không có kết quả", giống lúc mất mạng hoặc chưa có key.
  2. Regex + Gemini: gọi Gemini thật bằng GEMINI_API_KEY trong backend/.env.
Sau đó so từng trường trích xuất và kết luận RED/YELLOW/GREEN với nhãn gán tay.

Chạy:
  .\\.venv\\Scripts\\python.exe -m eval.ai_value             (cần key Gemini)
  .\\.venv\\Scripts\\python.exe -m eval.ai_value --offline   (chỉ regex, không gọi mạng)
Dữ liệu tổng hợp, một lượt chạy; Gemini có thể trả lời khác nhau giữa các lần chạy.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
from pathlib import Path
from statistics import median

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
CASES_FILE = Path(__file__).with_name("ai_value_cases.json")
ASSETS = ROOT / "demo" / "assets"
FIELDS = {
    "action": "Hiểu yêu cầu đóng học phí",
    "method": "Phương thức thanh toán",
    "payment_flow": "Chuyển tiền ngoài cổng",
    "bank": "Tên ngân hàng",
}
COLOR = {"RED": "ĐỎ", "YELLOW": "VÀNG", "GREEN": "XANH"}

# Đọc key trong backend/.env, rồi luôn dùng registry demo (dữ liệu tổng hợp) cho các ca này.
load_dotenv(ROOT / "backend" / ".env")
os.environ["TRUSTGATE_DATA_MODE"] = "demo"

from fastapi.testclient import TestClient  # noqa: E402  (import sau khi đặt biến môi trường)

import backend.ai_extractor as extractor  # noqa: E402
from backend.llm_provider import DEFAULT_MODEL  # noqa: E402
from backend.main import app  # noqa: E402

REAL_GEMINI = extractor.extract_with_gemini


class GeminiRecorder:
    """Gọi Gemini thật (thử lại 1 lần nếu lỗi) và đếm số lần Gemini trả lời được."""

    def __init__(self, delay: float):
        self.delay = delay
        self.answered = 0
        self.failed = 0
        self.latencies_ms: list[float] = []

    def __call__(self, text: str) -> dict | None:
        for attempt in range(2):
            time.sleep(self.delay * (1 if attempt == 0 else 3))  # tránh vượt hạn mức gói miễn phí
            started = time.perf_counter()
            result = REAL_GEMINI(text)
            if result is not None:
                self.answered += 1
                self.latencies_ms.append((time.perf_counter() - started) * 1000)
                return result
        self.failed += 1
        return None


def no_gemini(_text: str) -> None:
    return None


def scan(client: TestClient, case: dict) -> dict:
    data = case["input"]
    body = {"source": "web", "url": data["url"], "page_text": data["text"]}
    if data["qr"]:
        body["qr_image_base64"] = base64.b64encode((ASSETS / data["qr"]).read_bytes()).decode()
    response = client.post("/api/scan", json=body)
    response.raise_for_status()
    result = response.json()
    extracted = result.get("extracted") or {}
    return {"verdict": result["status"], **{field: extracted.get(field) for field in FIELDS}}


def run(client: TestClient, cases: list[dict], gemini_call) -> list[dict]:
    """Quét mọi ca với một cách gọi Gemini, rồi trả lại hàm gọi thật."""
    extractor.extract_with_gemini = gemini_call
    try:
        results = []
        for case in cases:
            before = getattr(gemini_call, "answered", 0)
            result = scan(client, case)
            result["gemini_answered"] = getattr(gemini_call, "answered", 0) > before
            results.append(result)
        return results
    finally:
        extractor.extract_with_gemini = REAL_GEMINI


def accepted(label) -> list:
    """Nhãn có thể là một giá trị hoặc danh sách các giá trị chấp nhận được."""
    return label if isinstance(label, list) else [label]


def field_scores(cases: list[dict], results: list[dict], field: str) -> tuple[int, int, int]:
    """Trả về (bắt đúng, số ca trang có nêu, số lần gán giá trị sai hoặc bịa)."""
    found = needed = wrong = 0
    for case, got in zip(cases, results):
        ok_values = accepted(case["expected"][field])
        if None not in ok_values:
            needed += 1
            found += got[field] in ok_values
        if got[field] is not None and got[field] not in ok_values:
            wrong += 1
    return found, needed, wrong


def verdict_scores(cases: list[dict], results: list[dict]) -> dict[str, int]:
    pairs = [(case["expected"]["verdict"], got["verdict"]) for case, got in zip(cases, results)]
    return {
        "exact": sum(expected == got for expected, got in pairs),
        "red_total": sum(expected == "RED" for expected, _ in pairs),
        "red_caught": sum(expected == "RED" and got == "RED" for expected, got in pairs),
        "false_green": sum(expected != "GREEN" and got == "GREEN" for expected, got in pairs),
        "false_red": sum(expected != "RED" and got == "RED" for expected, got in pairs),
    }


def gained(case: dict, regex: dict, gemini: dict) -> str:
    """Các trường regex bỏ sót hoặc gán sai nhưng có Gemini thì đúng."""
    names = [field for field in FIELDS
             if regex[field] not in accepted(case["expected"][field])
             and gemini[field] in accepted(case["expected"][field])]
    return ", ".join(names) or "—"


def report(cases: list[dict], regex: list[dict], gemini: list[dict] | None,
           recorder: GeminiRecorder | None, details: bool = False) -> None:
    count = len(cases)
    modes = [("Chỉ regex", regex)] + ([("Regex + Gemini", gemini)] if gemini else [])
    if recorder:
        model = os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_MODEL
        speed = f" · trung vị {median(recorder.latencies_ms):.0f} ms/lần" if recorder.latencies_ms else ""
        print(f"Model: {model} · Gemini trả lời {recorder.answered}/{count} ca{speed}")
        if recorder.failed:
            print(f"[CẢNH BÁO] {recorder.failed} ca Gemini không trả lời; các ca đó chạy như chỉ có regex.")
    else:
        print("Chế độ --offline: chỉ chạy regex, không gọi Gemini.")
    print()

    print("| Trường dữ liệu | " + " | ".join(f"{name}: bắt đúng | {name}: gán sai/bịa" for name, _ in modes) + " |")
    print("|---|" + "---:|---:|" * len(modes))
    for field, label in FIELDS.items():
        cells = []
        for _, results in modes:
            found, needed, wrong = field_scores(cases, results, field)
            cells += [f"{found}/{needed}", str(wrong)]
        print(f"| {label} | " + " | ".join(cells) + " |")
    print()

    scores = [verdict_scores(cases, results) for _, results in modes]
    rows = [
        (f"Kết luận đúng kỳ vọng ({count} ca)", lambda s: f"{s['exact']}/{count}"),
        ("Bắt được ca kỳ vọng ĐỎ", lambda s: f"{s['red_caught']}/{s['red_total']}"),
        ("Báo XANH sai (nguy hiểm nhất)", lambda s: str(s["false_green"])),
        ("Báo ĐỎ nhầm", lambda s: str(s["false_red"])),
    ]
    print("| Kết luận | " + " | ".join(name for name, _ in modes) + " |")
    print("|---|" + "---:|" * len(modes))
    for label, cell in rows:
        print(f"| {label} | " + " | ".join(cell(s) for s in scores) + " |")
    print()

    header = "| Ca | Nhóm | Kỳ vọng | Chỉ regex |"
    if gemini:
        header += " Regex + Gemini | Gemini thêm được |"
    print(header)
    print("|---|---|---|---|" + ("---|---|" if gemini else ""))
    for index, case in enumerate(cases):
        line = (f"| {case['id']} | {case['group']} | {COLOR[case['expected']['verdict']]} "
                f"| {COLOR[regex[index]['verdict']]} |")
        if gemini:
            mark = "" if gemini[index]["gemini_answered"] else " (Gemini không trả lời)"
            line += (f" {COLOR[gemini[index]['verdict']]}{mark} "
                     f"| {gained(case, regex[index], gemini[index])} |")
        print(line)
    print()
    print(f"Dữ liệu tổng hợp ({count} câu do nhóm viết, nhãn gán tay), registry demo, một lượt chạy.")
    if details:
        print()
        for index, case in enumerate(cases):
            for name, results in modes:
                values = ", ".join(f"{field}={results[index][field]}" for field in FIELDS)
                print(f"{case['id']} · {name}: {COLOR[results[index]['verdict']]} · {values}")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Đo riêng giá trị của Gemini (regex một mình so với regex + Gemini).")
    parser.add_argument("--offline", action="store_true", help="Chỉ chạy regex, không gọi Gemini.")
    parser.add_argument("--delay", type=float, default=1.0,
                        help="Số giây chờ trước mỗi lần gọi Gemini (mặc định 1).")
    parser.add_argument("--details", action="store_true", help="In thêm giá trị từng trường của mỗi ca.")
    args = parser.parse_args()

    cases = json.loads(CASES_FILE.read_text("utf-8"))["cases"]
    client = TestClient(app)
    regex = run(client, cases, no_gemini)

    gemini = recorder = None
    if not args.offline:
        if not os.getenv("GEMINI_API_KEY", "").strip():
            print("[CHƯA CÓ KEY] Điền GEMINI_API_KEY vào backend/.env, hoặc chạy lại với --offline.")
            return 2
        recorder = GeminiRecorder(args.delay)
        gemini = run(client, cases, recorder)
    report(cases, regex, gemini, recorder, args.details)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
