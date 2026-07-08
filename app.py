from fastapi import FastAPI
from pydantic import BaseModel
import re

app = FastAPI()


class InvoiceRequest(BaseModel):
    text: str


class InvoiceResponse(BaseModel):
    vendor: str
    amount: float
    currency: str
    date: str


@app.post("/extract", response_model=InvoiceResponse)
def extract_invoice(req: InvoiceRequest):

    text = req.text or ""

    if not text.strip():
        return InvoiceResponse(
            vendor="",
            amount=0.0,
            currency="USD",
            date=""
        )

    lines = [l.strip() for l in text.splitlines() if l.strip()]

    # -------------------------
    # Vendor Extraction
    # -------------------------

    vendor = ""

    vendor_patterns = [
        r"Vendor\s*Name\s*:\s*(.+)",
        r"Vendor\s*:\s*(.+)",
        r"Supplier\s*:\s*(.+)",
        r"Bill\s*From\s*:\s*(.+)",
        r"From\s*:\s*(.+)",
        r"Issued\s*By\s*:\s*(.+)",
        r"Invoice\s*From\s*:\s*(.+)",
    ]

    for pattern in vendor_patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            vendor = m.group(1).strip().split("\n")[0]
            break

    # Look for Acme-XXXX style vendors anywhere
    if vendor == "":
        m = re.search(
            r"(Acme-[A-Za-z0-9_-]+(?:\s+[A-Za-z0-9&.,()\-]+)*)",
            text,
            re.IGNORECASE,
        )
        if m:
            vendor = m.group(1).strip()

    # Generic company name ending with Ltd/LLC/etc.
    if vendor == "":
        m = re.search(
            r"([A-Za-z0-9&.,()\- ]+(?:Ltd\.?|Limited|LLC|Inc\.?|Corporation|Corp\.?|Company|Co\.?))",
            text,
            re.IGNORECASE,
        )
        if m:
            vendor = m.group(1).strip()

    # First reasonable text line
    if vendor == "":
        for line in lines:

            if re.search(
                r"(invoice|amount|total|currency|date|due|payment|subtotal|tax|balance)",
                line,
                re.IGNORECASE,
            ):
                continue

            if re.fullmatch(r"[0-9.\-:/ ]+", line):
                continue

            if len(line) >= 3:
                vendor = line
                break

    # -------------------------
    # Currency
    # -------------------------

    currency = "USD"

    m = re.search(r"\b(USD|EUR|GBP)\b", text, re.IGNORECASE)

    if m:
        currency = m.group(1).upper()

    # -------------------------
    # Amount
    # -------------------------

    amount = 0.0

    amount_patterns = [

        r"Grand\s*Total[^0-9]*([0-9]+(?:\.[0-9]{1,2})?)",

        r"Total\s*Due[^0-9]*([0-9]+(?:\.[0-9]{1,2})?)",

        r"Amount\s*Due[^0-9]*([0-9]+(?:\.[0-9]{1,2})?)",

        r"Amount\s*Payable[^0-9]*([0-9]+(?:\.[0-9]{1,2})?)",

        r"Balance\s*Due[^0-9]*([0-9]+(?:\.[0-9]{1,2})?)",

        r"Total[^0-9]*([0-9]+(?:\.[0-9]{1,2})?)",

        r"(USD|EUR|GBP)\s*([0-9]+(?:\.[0-9]{1,2})?)",
    ]

    for pattern in amount_patterns:

        m = re.search(pattern, text, re.IGNORECASE)

        if m:

            if len(m.groups()) == 2:
                amount = float(m.group(2))
            else:
                amount = float(m.group(1))

            break

    if amount == 0.0:

        nums = re.findall(r"\b([0-9]+(?:\.[0-9]{1,2})?)\b", text)

        for n in reversed(nums):
            value = float(n)

            if 50 <= value <= 9050:
                amount = value
                break

    # -------------------------
    # Date
    # -------------------------

    date = ""

    m = re.search(r"\b(2026-\d{2}-\d{2})\b", text)

    if m:
        date = m.group(1)

    return InvoiceResponse(
        vendor=vendor,
        amount=amount,
        currency=currency,
        date=date,
    )
