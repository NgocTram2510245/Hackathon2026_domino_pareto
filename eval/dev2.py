"""Offline QR verification benchmark. Run with python -m eval.dev2."""

import json
from collections import Counter
from datetime import date
from math import ceil
from pathlib import Path
from time import perf_counter

from backend.verification import verify_payment
from eval.dev2_fixtures import image_fixture, web_fixture

DIRECTORY = Path(__file__).resolve().parent


def main():
    cases = json.loads((DIRECTORY / "dev2_cases.json").read_text("utf-8"))
    truth = json.loads((DIRECTORY / "dev2_ground_truth.json").read_text("utf-8"))
    if len(cases) != len(truth) or {case["id"] for case in cases} != truth.keys():
        raise ValueError("Case IDs and ground truth must match exactly")
    totals = Counter()
    latencies = []
    for case in cases:
        context = web_fixture(case)
        image = image_fixture(case)
        start = perf_counter()
        result = verify_payment({"url": case.get("url", context["url"])}, context["extracted"], image,
                                same_payment_request=case.get("same_payment_request", True),
                                data_mode=case.get("mode", "demo"),
                                today=date.fromisoformat(case.get("as_of", "2026-12-12")))
        latencies.append((perf_counter() - start) * 1000)
        expected, code, status, qr_status = truth[case["id"]]
        actual = result["status"]
        ids = {item["id"] for item in result["evidence"]}
        check_ok = any(c["code"] == code and c["status"] == status and c["evidence_ids"]
                       and set(c["evidence_ids"]) <= ids for c in result["checks"])
        passed = expected == actual and check_ok and result["qr"]["status"] == qr_status
        totals["passed"] += passed
        totals["verdict"] += expected == actual
        totals[expected] += 1
        totals["detected"] += expected == actual == "RED"
        totals["false_positive"] += expected == "GREEN" and actual == "RED"
        totals["yellow"] += actual == "YELLOW"
        if qr_status in {"DECODED", "UNSUPPORTED"}:
            totals["readable"] += 1
            totals["decoded"] += result["qr"]["status"] in {"DECODED", "UNSUPPORTED"}
        if actual in {"RED", "YELLOW"}:
            totals["warnings"] += 1
            totals["covered"] += check_ok and expected == actual
        print(case["id"], actual, code, "OK" if passed else "FAIL")
    count = len(cases)
    print(f"Synthetic inputs, real decoder: verdict {totals['verdict']}/{count}, "
          f"verdict + check + QR status {totals['passed']}/{count}")
    print(f"Detection {totals['detected']}/{totals['RED']}, false positives on valid cases "
          f"{totals['false_positive']}/{totals['GREEN']}, YELLOW {totals['yellow']}/{count}")
    print(f"Readable single QR decoded {totals['decoded']}/{totals['readable']}, "
          f"warnings with expected evidence {totals['covered']}/{totals['warnings']}, "
          f"core p95 {sorted(latencies)[ceil(count * .95) - 1]:.1f} ms")
    return 0 if totals["passed"] == count else 1


if __name__ == "__main__":
    raise SystemExit(main())
