"""Three-tier ablation benchmark across the 32 dev2 cases. Run with python -m eval.ablation."""

from __future__ import annotations

import json
from datetime import date
from math import ceil
from pathlib import Path
from time import perf_counter

from backend.verification import verify_payment
from eval.dev2_fixtures import image_fixture, web_fixture

DIRECTORY = Path(__file__).resolve().parent


def _evaluate_tier(name: str, cases: list[dict], truth: dict[str, list[str]], mode: str) -> dict[str, object]:
    latencies: list[float] = []
    total_red = 0
    detected_red = 0
    qr_fraud_total = 0
    qr_fraud_detected = 0
    total_green = 0
    false_positive = 0
    exact_verdict = 0

    for case in cases:
        context = web_fixture(case)
        image = image_fixture(case) if mode == "full" else None
        extracted = context["extracted"] if mode in {"domain_text", "full"} else None
        same_req = case.get("same_payment_request", True) if mode == "full" else False
        as_of = date.fromisoformat(case.get("as_of", "2026-12-12"))

        start = perf_counter()
        result = verify_payment(
            {"url": case.get("url", context["url"])},
            extracted,
            image,
            same_payment_request=same_req,
            data_mode=case.get("mode", "demo"),
            today=as_of,
        )
        latencies.append((perf_counter() - start) * 1000)

        expected, code, _, _ = truth[case["id"]]
        actual = result["status"]
        if actual == expected:
            exact_verdict += 1
        if expected == "RED":
            total_red += 1
            if actual == "RED":
                detected_red += 1
            if code.startswith("QR_") or code == "ACCOUNT_POLICY":
                qr_fraud_total += 1
                if actual == "RED":
                    qr_fraud_detected += 1
        elif expected == "GREEN":
            total_green += 1
            if actual == "RED":
                false_positive += 1

    count = len(cases)
    p95_ms = sorted(latencies)[ceil(count * 0.95) - 1]
    return {
        "name": name,
        "detected_red": detected_red,
        "total_red": total_red,
        "qr_fraud_detected": qr_fraud_detected,
        "qr_fraud_total": qr_fraud_total,
        "false_positive": false_positive,
        "total_green": total_green,
        "exact_verdict": exact_verdict,
        "count": count,
        "p95_ms": p95_ms,
    }


def main() -> int:
    cases = json.loads((DIRECTORY / "dev2_cases.json").read_text("utf-8"))
    truth = json.loads((DIRECTORY / "dev2_ground_truth.json").read_text("utf-8"))
    tiers = [
        _evaluate_tier("1. Domain Only", cases, truth, "domain_only"),
        _evaluate_tier("2. Domain + Context (không đọc QR)", cases, truth, "domain_text"),
        _evaluate_tier("3. TrustGate AI Full (4 lớp)", cases, truth, "full"),
    ]

    print("| Cấu hình | Phát hiện gian lận (RED) | Bắt mâu thuẫn QR / chính sách | Báo đỏ nhầm (FP) | Khớp verdict (32 ca) | Độ trễ p95 |")
    print("|---|---:|---:|---:|---:|---:|")
    for row in tiers:
        red_pct = round(100 * row["detected_red"] / row["total_red"])
        qr_pct = round(100 * row["qr_fraud_detected"] / row["qr_fraud_total"])
        print(
            f"| {row['name']} | {row['detected_red']}/{row['total_red']} ({red_pct}%) "
            f"| {row['qr_fraud_detected']}/{row['qr_fraud_total']} ({qr_pct}%) "
            f"| {row['false_positive']}/{row['total_green']} "
            f"| {row['exact_verdict']}/{row['count']} "
            f"| {row['p95_ms']:.1f} ms |"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
