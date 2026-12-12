"""Run the Dev 2 module offline using a synthetic guarded extraction fixture."""

import argparse
import base64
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
    parser.add_argument("--request", action="store_true", help="Print the public /api/scan request as JSON")
    args = parser.parse_args()
    context = json.loads(args.context.read_text(encoding="utf-8"))
    image = args.image.read_bytes()
    if args.request:
        result = dict(source="web", url=args.page_url or context["url"], page_text=context["page_text"],
                      qr_image_base64=base64.b64encode(image).decode("ascii"))
    else:
        result = run_fixture(context, image, args.page_url)
    print(json.dumps(result, ensure_ascii=args.request, indent=2))


if __name__ == "__main__":
    main()
