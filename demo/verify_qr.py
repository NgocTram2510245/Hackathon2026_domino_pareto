"""Run the Dev 2 module offline using a synthetic guarded extraction fixture."""

import argparse
import json
from datetime import date
from pathlib import Path

from backend.verification import verify_payment

DEMO = Path(__file__).resolve().parent


def run_fixture(context, image, page_url=None):
    extracted = context["extracted"]
    as_of = date(2026, 12, 12)
    result = verify_payment({"url": page_url or context["url"]}, extracted, image,
                            same_payment_request=extracted.get("same_payment_request") is True,
                            data_mode="demo", today=as_of)
    return dict(as_of=as_of.isoformat(), extraction_source="fixture", **result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, nargs="?", default=DEMO / "assets" / "account-b.png")
    parser.add_argument("--context", type=Path, default=DEMO / "dev2_context.json")
    parser.add_argument("--page-url", help="Observed page URL for the local demo")
    args = parser.parse_args()
    context = json.loads(args.context.read_text(encoding="utf-8"))
    result = run_fixture(context, args.image.read_bytes(), args.page_url)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
