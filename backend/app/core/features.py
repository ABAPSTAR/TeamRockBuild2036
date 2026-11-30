"""Feature engineering for the mismatch-cause classifier.

The SAME function is used when training (synthetic data) and in production, so there is no train/serve skew.
"""
from rapidfuzz import fuzz

from .normalize import norm_inv

CAUSES = [
    "matched", "gstin_mismatch", "period_difference", "rate_error",
    "amount_mismatch", "invoice_no_typo", "tax_type_mismatch", "not_filed",
]

FEATURES = [
    "has_candidate", "gstin_exact", "gstin_sim", "same_pan", "inv_exact_norm", "inv_sim",
    "date_diff_days", "period_gap_months", "taxable_diff_pct", "tax_diff_pct",
    "book_rate", "cand_rate", "rate_diff", "name_sim", "same_tax_type",
]


def rate_of(r: dict) -> float:
    t = r["taxable_value"]
    return min(r["total_tax"] / t, 0.5) if t else 0.0


def same_pan(a: str, b: str) -> bool:
    return len(a) >= 12 and len(b) >= 12 and a[2:12] == b[2:12]


def _ym_index(p):
    if not p:
        return None
    y, m = p.split("-")
    return int(y) * 12 + int(m)


def period_gap(book: dict, cand: dict) -> int:
    """Months between the book's claim period and the period the supplier reported it (positive = reported later)."""
    a, b = _ym_index(book.get("period")), _ym_index(cand.get("period"))
    if a is None or b is None:
        return 0
    return max(-12, min(12, b - a))


def date_diff_days(book: dict, cand: dict) -> int:
    from datetime import date

    try:
        a = date.fromisoformat(book["invoice_date"])
        b = date.fromisoformat(cand["invoice_date"])
    except (TypeError, ValueError, KeyError):
        return 0
    return min(abs((a - b).days), 400)


def build_features(book: dict, cand) -> list:
    br = rate_of(book)
    if cand is None:
        return [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, br, 0, 0, 0, 1]
    bt = book["taxable_value"] or 1.0
    btax = max(book["total_tax"], 1.0)
    cr = rate_of(cand)
    ni_b, ni_c = norm_inv(book["invoice_no"]), norm_inv(cand["invoice_no"])
    return [
        1,
        int(book["gstin"] == cand["gstin"]),
        fuzz.ratio(book["gstin"], cand["gstin"]),
        int(same_pan(book["gstin"], cand["gstin"])),
        int(ni_b == ni_c),
        fuzz.ratio(ni_b, ni_c),
        date_diff_days(book, cand),
        period_gap(book, cand),
        min(abs(book["taxable_value"] - cand["taxable_value"]) / abs(bt), 1.0),
        min(abs(book["total_tax"] - cand["total_tax"]) / btax, 1.0),
        br, cr, abs(br - cr),
        fuzz.token_set_ratio((book.get("supplier_name") or "").lower(), (cand.get("supplier_name") or "").lower()),
        int((book["igst"] > 0) == (cand["igst"] > 0)),
    ]
