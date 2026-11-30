"""Parsing + normalising purchase registers and GSTR-2B files into one invoice structure."""
import csv
import io
import json
import re

import pandas as pd

_ALNUM36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")


def _k(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


ALIASES = {
    "gstin": ["GSTIN", "GSTIN of supplier", "Supplier GSTIN", "Vendor GSTIN", "GSTIN/UIN", "GSTIN/UIN of Supplier", "ctin"],
    "supplier_name": ["Supplier Name", "Supplier", "Trade Name", "Legal Name", "Trade/Legal name", "Vendor", "Vendor Name", "Party Name"],
    "invoice_no": ["Invoice Number", "Invoice No", "Invoice No.", "Inv No", "Bill No", "Document Number", "Doc No", "inum"],
    "invoice_date": ["Invoice Date", "Date", "Bill Date", "Document Date", "Inv Date", "dt"],
    "taxable_value": ["Taxable Value", "Taxable Amount", "Taxable", "Taxable Value (₹)", "txval", "Basic Value"],
    "cgst": ["CGST", "Central Tax", "Central Tax(₹)", "CGST Amount"],
    "sgst": ["SGST", "State/UT Tax", "State Tax", "SGST/UTGST", "SGST Amount", "State/UT Tax(₹)"],
    "igst": ["IGST", "Integrated Tax", "Integrated Tax(₹)", "IGST Amount"],
    "invoice_value": ["Invoice Value", "Invoice Value(₹)", "Total Value", "Grand Total", "Total"],
    "period": ["Return Period", "GSTR-2B Period", "Period", "Tax Period", "ITC Period", "Claim Period"],
    "email": ["Email", "Supplier Email", "Vendor Email", "Email ID"],
}
_ALIAS_LOOKUP = {_k(n): key for key, names in ALIASES.items() for n in names}


def _s(v) -> str:
    if v is None:
        return ""
    s = str(v).strip()
    return "" if s.lower() in ("nan", "none", "nat") else s


def to_float(v) -> float:
    s = _s(v).replace(",", "").replace("₹", "").replace("Rs.", "").strip()
    if s in ("", "-"):
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def norm_gstin(v) -> str:
    return re.sub(r"\s", "", _s(v)).upper()


def norm_inv(v) -> str:
    """Invoice-number key: upper-case letters and digits only (ignores / - spaces and case)."""
    return re.sub(r"[^A-Z0-9]", "", _s(v).upper())


def to_date(v):
    s = _s(v)
    if not s:
        return None
    ts = pd.to_datetime(s, dayfirst=True, errors="coerce", format="mixed")
    return None if pd.isna(ts) else ts.strftime("%Y-%m-%d")


def parse_period(v):
    """Return 'YYYY-MM' from 042025, 04-2025, 2025-04, Apr-2025, ... or None."""
    s = _s(v)
    if not s:
        return None
    m = re.fullmatch(r"(\d{2})[-/ ]?(\d{4})", s)
    if m and 1 <= int(m.group(1)) <= 12:
        return f"{m.group(2)}-{m.group(1)}"
    m = re.fullmatch(r"(\d{4})[-/](\d{1,2})", s)
    if m and 1 <= int(m.group(2)) <= 12:
        return f"{m.group(1)}-{int(m.group(2)):02d}"
    ts = pd.to_datetime(s, errors="coerce", format="mixed")
    return None if pd.isna(ts) else ts.strftime("%Y-%m")


def gstin_checksum(first14: str) -> str:
    total = 0
    for i, ch in enumerate(first14):
        p = _ALNUM36.index(ch) * (1 if i % 2 == 0 else 2)
        total += p // 36 + p % 36
    return _ALNUM36[(36 - total % 36) % 36]


def gstin_valid(g: str) -> bool:
    return bool(g) and bool(GSTIN_RE.match(g)) and gstin_checksum(g[:14]) == g[14]


# ---------- tables ----------

def _raw_rows(content: bytes, filename: str):
    name = filename.lower()
    if name.endswith((".xlsx", ".xlsm")):
        df = pd.read_excel(io.BytesIO(content), header=None, dtype=str, sheet_name=0)
        return [[_s(c) for c in row] for row in df.values.tolist()]
    if name.endswith((".csv", ".txt")):
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = content.decode("latin-1")
        rows = list(csv.reader(io.StringIO(text)))
        width = max((len(r) for r in rows), default=0)
        return [[_s(c) for c in r] + [""] * (width - len(r)) for r in rows]
    raise ValueError(f"Unsupported table format: {filename}. Use .csv or .xlsx")


def load_table(content: bytes, filename: str) -> pd.DataFrame:
    rows = _raw_rows(content, filename)
    header_idx = None
    for i, row in enumerate(rows[:25]):
        if sum(1 for c in row if _k(c) in _ALIAS_LOOKUP) >= 3:
            header_idx = i
            break
    if header_idx is None:
        raise ValueError(
            f"{filename}: could not find a header row. Expected columns such as GSTIN, Invoice Number, "
            "Invoice Date, Taxable Value, CGST, SGST, IGST."
        )
    seen, cols = {}, []
    for c in rows[header_idx]:
        c = c or "unnamed"
        seen[c] = seen.get(c, 0) + 1
        cols.append(c if seen[c] == 1 else f"{c}__{seen[c]}")
    return pd.DataFrame(rows[header_idx + 1:], columns=cols)


def map_columns(columns) -> dict:
    mapping = {}
    for c in columns:
        key = _ALIAS_LOOKUP.get(_k(c))
        if key and key not in mapping:
            mapping[key] = c
    return mapping


def rows_from_df(df: pd.DataFrame, source: str) -> list:
    cols = map_columns(df.columns)
    need = [k for k in ("gstin", "invoice_no") if k not in cols]
    if "taxable_value" not in cols and "invoice_value" not in cols:
        need.append("taxable_value")
    if need:
        raise ValueError(f"{source}: missing required column(s): {', '.join(need)}. Found: {list(df.columns)}")
    out = []
    for r in df.to_dict("records"):
        def g(k):
            return r.get(cols[k]) if k in cols else None

        gstin, inv = norm_gstin(g("gstin")), _s(g("invoice_no"))
        if not gstin and not inv:
            continue
        cgst, sgst, igst = to_float(g("cgst")), to_float(g("sgst")), to_float(g("igst"))
        tax = round(cgst + sgst + igst, 2)
        inv_val = to_float(g("invoice_value"))
        taxable = to_float(g("taxable_value")) if "taxable_value" in cols else round(inv_val - tax, 2)
        date = to_date(g("invoice_date"))
        out.append({
            "gstin": gstin,
            "supplier_name": _s(g("supplier_name")),
            "invoice_no": inv,
            "invoice_date": date,
            "taxable_value": round(taxable, 2),
            "cgst": cgst, "sgst": sgst, "igst": igst,
            "total_tax": tax,
            "total_value": inv_val or round(taxable + tax, 2),
            "period": parse_period(g("period")) or (date[:7] if date else None),
            "email": _s(g("email")),
        })
    if not out:
        raise ValueError(f"{source}: no invoice rows found")
    return out


def rows_from_gstr2b_json(data: dict) -> list:
    """Best-effort parser for the GSTR-2B JSON downloaded from the GST portal (b2b section)."""
    root = data.get("data", data) if isinstance(data, dict) else {}
    period = parse_period(root.get("rtnprd") or data.get("rtnprd"))
    docdata = root.get("docdata", root)
    b2b = docdata.get("b2b") if isinstance(docdata, dict) else None
    if b2b is None:
        raise ValueError("Unrecognised GSTR-2B JSON: could not find the 'b2b' section")
    out = []
    for sup in b2b or []:
        ctin, name = norm_gstin(sup.get("ctin")), _s(sup.get("trdnm"))
        for inv in sup.get("inv", []) or []:
            items = inv.get("items") or []
            src = items if items else [inv]
            txval = sum(to_float(i.get("txval")) for i in src)
            cgst = sum(to_float(i.get("cgst")) for i in src)
            sgst = sum(to_float(i.get("sgst")) for i in src)
            igst = sum(to_float(i.get("igst")) for i in src)
            date = to_date(inv.get("dt"))
            tax = round(cgst + sgst + igst, 2)
            out.append({
                "gstin": ctin, "supplier_name": name, "invoice_no": _s(inv.get("inum")),
                "invoice_date": date, "taxable_value": round(txval, 2),
                "cgst": round(cgst, 2), "sgst": round(sgst, 2), "igst": round(igst, 2),
                "total_tax": tax, "total_value": to_float(inv.get("val")) or round(txval + tax, 2),
                "period": period or (date[:7] if date else None), "email": "",
            })
    if not out:
        raise ValueError("GSTR-2B JSON contained no b2b invoices")
    return out


def parse_gstr2b(content: bytes, filename: str) -> list:
    if filename.lower().endswith(".json"):
        return rows_from_gstr2b_json(json.loads(content.decode("utf-8-sig")))
    return rows_from_df(load_table(content, filename), filename)
