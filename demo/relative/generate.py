"""Synthetic QR images for the "Sổ tin cậy" page (a relative asks for an urgent transfer).

Run from the repo root:  .venv\\Scripts\\python.exe -m demo.relative.generate
Bank 000000 and the 000DEMO... accounts are synthetic identifiers, not real accounts.
"""

from binascii import crc_hqx
from pathlib import Path

from eval.dev2_fixtures import qr_png

OUT = Path(__file__).resolve().parent.parent / "assets" / "relative"
SAMPLES = {
    "qr-me.png": ("000000", "000DEMOME", 5000000, "CHUYEN TIEN"),  # account saved for "Mẹ"
    "qr-la.png": ("000000", "000DEMOLA", 5000000, "CHUYEN TIEN"),  # an account nobody saved
}


def tlv(tag, value):
    return f"{tag}{len(value):02}{value}"


def payload(bank, account, amount, note):
    """Static VietQR (NAPAS 247 transfer to an account) with an amount and a note."""
    beneficiary = tlv("00", bank) + tlv("01", account)
    merchant = tlv("00", "A000000727") + tlv("01", beneficiary) + tlv("02", "QRIBFTTA")
    body = "000201010211" + tlv("38", merchant) + "5303704" + tlv("54", str(amount))
    body += "5802VN" + tlv("62", tlv("08", note)) + "6304"
    return body + f"{crc_hqx(body.encode('ascii'), 0xFFFF):04X}"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fields in SAMPLES.items():
        (OUT / name).write_bytes(qr_png(payload(*fields)))
        print(OUT / name)


if __name__ == "__main__":
    main()
