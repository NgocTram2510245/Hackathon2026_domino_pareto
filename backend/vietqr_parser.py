"""NAPAS 247 account transfers, VND only. Never infer account ownership."""

import re
from binascii import crc_hqx


def qr_result(status, kind=None, reason=None, **fields):
    return dict(status=status, type=kind, reason=reason, account=None, bank_bin=None,
                amount=None, description=None, crc_valid=None, url=None, initiation_method=None,
                invoice_reference=None, payment_reference=None, student_id=None) | fields


def _tlv(text):
    fields = {}
    pos = 0
    while pos < len(text):
        header = text[pos:pos + 4]
        if not re.fullmatch(r"[0-9]{4}", header):
            raise ValueError("INVALID_TLV")
        tag, size = header[:2], int(header[2:])
        pos += 4
        if not size or pos + size > len(text) or tag in fields:
            raise ValueError("INVALID_TLV")
        fields[tag] = text[pos:pos + size]
        pos += size
    return fields


def parse_vietqr(payload: str) -> dict:
    """Return null payment fields on invalid/unsupported input, including bad CRC."""
    crc_valid = None
    try:
        if not isinstance(payload, str) or not 8 <= len(payload) <= 4096:
            raise ValueError("INVALID_LENGTH")
        fields = _tlv(payload)
        if next(reversed(fields)) != "63" or not re.fullmatch("[A-Fa-f0-9]{4}", fields["63"]):
            raise ValueError("INVALID_CRC_FIELD")
        crc_valid = crc_hqx(payload[:-4].encode("utf-8"), 0xFFFF) == int(fields["63"], 16)
        if not crc_valid:
            raise ValueError("INVALID_CRC")
        if next(iter(fields)) != "00" or fields["00"] != "01":
            raise ValueError("UNSUPPORTED_VERSION")
        if ({"52", "53", "58", "59", "60"} <= fields.keys()
                and any("02" <= tag <= "51" for tag in fields)
                and not fields.get("38", "").startswith("0010A000000727")):
            return qr_result("UNSUPPORTED", "UNSUPPORTED", "UNSUPPORTED_EMVCO", crc_valid=True)
        if fields["01"] not in {"11", "12"}:
            raise ValueError("UNSUPPORTED_INITIATION")
        if fields["53"] != "704" or fields["58"] != "VN":
            raise ValueError("UNSUPPORTED_CURRENCY_OR_COUNTRY")
        if any(tag in fields for tag in ("55", "56", "57")):
            raise ValueError("UNSUPPORTED_FEE")
        if any("02" <= tag <= "51" and tag != "38" for tag in fields):
            raise ValueError("MULTIPLE_OR_UNSUPPORTED_NETWORKS")
        merchant = _tlv(fields["38"])
        if merchant["00"] != "A000000727" or merchant["02"] != "QRIBFTTA":
            raise ValueError("UNSUPPORTED_SERVICE")
        beneficiary = _tlv(merchant["01"])
        bank, account = beneficiary["00"], beneficiary["01"]
        if not re.fullmatch("[0-9]{6}", bank) or not re.fullmatch("[a-zA-Z0-9]{1,19}", account):
            raise ValueError("UNSUPPORTED_BENEFICIARY")
        amount = None
        if "54" in fields:
            value = fields["54"]
            if len(value) > 13 or not re.fullmatch(r"[0-9]+(?:\.0{1,2})?", value):
                raise ValueError("INVALID_VND_AMOUNT")
            amount = int(value.split(".")[0])
            if amount == 0:
                raise ValueError("INVALID_VND_AMOUNT")
        additional = _tlv(fields.get("62", ""))
        if any(len(additional.get(tag, "")) > 25 for tag in ("01", "05", "08")):
            raise ValueError("INVALID_ADDITIONAL_FIELD")
        # EMV merchant-presented templates may prompt for a value with "***".
        additional = {key: value for key, value in additional.items() if value != "***"}
        return qr_result("DECODED", "VIETQR", account=account, bank_bin=bank,
                         amount=amount, description=additional.get("08"), crc_valid=True,
                         initiation_method=fields["01"], invoice_reference=additional.get("01"),
                         payment_reference=additional.get("05"),
                         beneficiary=fields["59"] if 0 < len(fields.get("59", "")) <= 25 else None)
    except KeyError:
        reason = "MISSING_FIELD"
    except ValueError as exc:
        reason = str(exc)
    return qr_result("UNSUPPORTED", "VIETQR", reason, crc_valid=crc_valid)
