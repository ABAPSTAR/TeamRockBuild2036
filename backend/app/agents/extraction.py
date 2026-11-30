"""Extraction Agent: turns uploaded files into structured invoice rows."""
from .. import llm
from ..core.normalize import (_s, load_table, norm_gstin, parse_gstr2b, parse_period, rows_from_df, to_date, to_float)

_MEDIA = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
_PROMPT = (
    "Extract this Indian GST tax invoice. Return ONLY a JSON object with keys: gstin (supplier GSTIN), supplier_name, "
    "invoice_no, invoice_date (YYYY-MM-DD), taxable_value, cgst, sgst, igst (numbers, 0 if absent), invoice_value. "
    "Use null for anything you cannot read. Do not guess."
)


def _from_document(name: str, content: bytes, media: str) -> dict:
    if not llm.available():
        raise ValueError(f"{name}: PDF/image extraction needs ANTHROPIC_API_KEY. Upload a .csv/.xlsx purchase register instead.")
    d = llm.parse_json(llm.complete_with_file("You extract structured data from invoices.", _PROMPT, content, media))
    cgst, sgst, igst = to_float(d.get("cgst")), to_float(d.get("sgst")), to_float(d.get("igst"))
    tax = round(cgst + sgst + igst, 2)
    date = to_date(d.get("invoice_date"))
    taxable = to_float(d.get("taxable_value")) or round(to_float(d.get("invoice_value")) - tax, 2)
    return {
        "gstin": norm_gstin(d.get("gstin")), "supplier_name": _s(d.get("supplier_name")), "invoice_no": _s(d.get("invoice_no")),
        "invoice_date": date, "taxable_value": round(taxable, 2), "cgst": cgst, "sgst": sgst, "igst": igst,
        "total_tax": tax, "total_value": to_float(d.get("invoice_value")) or round(taxable + tax, 2),
        "period": parse_period(date[:7]) if date else None, "email": "",
    }


def _assign_ids(rows: list, prefix: str) -> list:
    for i, r in enumerate(rows):
        r["id"] = f"{prefix}-{i + 1:04d}"
    return rows


def extract_purchases(files: list):
    """files: [(filename, bytes)] -> (rows, notes)"""
    rows, notes = [], []
    for name, content in files:
        lower = name.lower()
        ext = lower[lower.rfind("."):] if "." in lower else ""
        if ext in (".csv", ".xlsx", ".xlsm", ".txt"):
            part = rows_from_df(load_table(content, name), name)
            rows += part
            notes.append(f"{name}: {len(part)} invoices read")
        elif ext in _MEDIA:
            rows.append(_from_document(name, content, _MEDIA[ext]))
            notes.append(f"{name}: 1 invoice extracted with AI (verify the values)")
        else:
            raise ValueError(f"Unsupported file type: {name}")
    if not rows:
        raise ValueError("No purchase invoices found in the uploaded files")
    return _assign_ids(rows, "B"), notes


def extract_gstr2b(name: str, content: bytes) -> list:
    return _assign_ids(parse_gstr2b(content, name), "G")
