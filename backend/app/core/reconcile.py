"""Deterministic matching (rules + fuzzy) with ML cause classification for the exceptions."""
from collections import Counter, defaultdict

from rapidfuzz import fuzz

from ..ml.classifier import predict_causes, rule_cause
from .features import build_features, date_diff_days, period_gap, same_pan
from .normalize import gstin_valid, norm_inv

TOL = 1.0  # rupees
BLOCK_KEYS = ("taxable_value", "cgst", "sgst", "igst", "total_tax", "invoice_no", "invoice_date", "gstin", "supplier_name", "period")


def _block(r):
    return {k: r.get(k) for k in BLOCK_KEYS}


def _within_tol(b, g):
    return abs(b["taxable_value"] - g["taxable_value"]) <= TOL and all(abs(b[k] - g[k]) <= TOL for k in ("cgst", "sgst", "igst"))


def _score(b, g):
    s = 0.0
    if b["gstin"] == g["gstin"]:
        s += 40
    elif same_pan(b["gstin"], g["gstin"]) or fuzz.ratio(b["gstin"], g["gstin"]) >= 85:
        s += 25
    s += 0.3 * fuzz.ratio(norm_inv(b["invoice_no"]), norm_inv(g["invoice_no"]))
    bt = b["taxable_value"]
    if bt:
        rel = abs(bt - g["taxable_value"]) / bt
        s += 20 if rel <= 0.01 else (10 if rel <= 0.05 else 0)
    dd = date_diff_days(b, g)
    s += 10 if dd <= 7 else (5 if dd <= 45 else 0)
    return s


def _risk(b, g, cause):
    if cause == "matched":
        return 0.0
    if g is None or cause in ("gstin_mismatch", "period_difference", "invoice_no_typo", "tax_type_mismatch"):
        return round(b["total_tax"], 2)
    return round(min(abs(b["total_tax"] - g["total_tax"]), b["total_tax"]), 2)


def _priority(risk, cause):
    if cause == "matched":
        return "none"
    return "high" if risk >= 10000 else ("medium" if risk >= 2000 else "low")


def _pair(book, gst):
    used, pairs, leftover = set(), [], []
    exact = defaultdict(list)
    for j, g in enumerate(gst):
        exact[(g["gstin"], norm_inv(g["invoice_no"]))].append(j)
    for bi, b in enumerate(book):
        avail = [j for j in exact.get((b["gstin"], norm_inv(b["invoice_no"])), []) if j not in used]
        if avail:
            used.add(avail[0])
            pairs.append((bi, avail[0], True))
        else:
            leftover.append(bi)
    by_gstin, by_inv, by_tax = defaultdict(list), defaultdict(list), defaultdict(list)
    for j, g in enumerate(gst):
        if j not in used:
            by_gstin[g["gstin"]].append(j)
            by_inv[norm_inv(g["invoice_no"])].append(j)
            by_tax[round(g["taxable_value"])].append(j)
    # Pass 2: fuzzy candidates, assigned best-score-first so one supplier's similar invoice numbers cannot steal a partner.
    scored = []
    for bi in leftover:
        b = book[bi]
        cands = set(by_gstin.get(b["gstin"], [])) | set(by_inv.get(norm_inv(b["invoice_no"]), []))
        tb = round(b["taxable_value"])
        for d in (-1, 0, 1):
            cands |= set(by_tax.get(tb + d, []))
        for j in cands:
            g = gst[j]
            if b["taxable_value"] and abs(b["taxable_value"] - g["taxable_value"]) / b["taxable_value"] > 0.05:
                continue  # amounts must be close, otherwise it is a different invoice
            sc = _score(b, g)
            if sc >= 50:
                scored.append((sc, bi, j))
    scored.sort(key=lambda t: -t[0])
    assigned = {}
    for sc, bi, j in scored:
        if bi not in assigned and j not in used:
            assigned[bi] = j
            used.add(j)
    for bi in leftover:
        pairs.append((bi, assigned.get(bi), False))
    return pairs, used


def reconcile(book: list, gst: list) -> list:
    pairs, used = _pair(book, gst)
    pairs.sort(key=lambda p: p[0])
    results, todo = [], []
    for bi, gj, exact in pairs:
        b, g = book[bi], (gst[gj] if gj is not None else None)
        flags = [] if gstin_valid(b["gstin"]) else ["invalid_gstin_in_books"]
        row = {
            "id": b["id"], "status": "mismatch", "cause": "", "confidence": None,
            "supplier_name": b["supplier_name"] or (g or {}).get("supplier_name", ""),
            "gstin": b["gstin"], "invoice_no": b["invoice_no"], "invoice_date": b["invoice_date"],
            "book": _block(b), "gstr2b": _block(g) if g else None, "email": b.get("email", ""),
            "itc_at_risk": 0.0, "itc_opportunity": 0.0, "priority": "none",
            "explanation": "", "action": "", "explained_by": "", "flags": flags,
        }
        if g is not None and exact and _within_tol(b, g) and period_gap(b, g) <= 0:
            row.update(status="matched", cause="matched", confidence=1.0, explained_by="rules")
        else:
            todo.append((len(results), build_features(b, g), b, g))
        results.append(row)
    preds = predict_causes([t[1] for t in todo])
    for (ri, feats, b, g), (cause, conf) in zip(todo, preds):
        if cause == "matched":  # model says fine but rules say outside tolerance -> trust the rules
            cause = rule_cause(feats)
            if cause == "matched":
                cause = "amount_mismatch"
            conf = min(conf, 0.6)
        row = results[ri]
        row["cause"], row["confidence"] = cause, round(conf, 3)
        row["status"] = "not_in_2b" if cause == "not_filed" else "mismatch"
        row["itc_at_risk"] = _risk(b, g, cause)
        row["priority"] = _priority(row["itc_at_risk"], cause)
    for j, g in enumerate(gst):
        if j in used:
            continue
        results.append({
            "id": g["id"], "status": "not_in_books", "cause": "not_in_books", "confidence": None,
            "supplier_name": g["supplier_name"], "gstin": g["gstin"], "invoice_no": g["invoice_no"],
            "invoice_date": g["invoice_date"], "book": None, "gstr2b": _block(g), "email": "",
            "itc_at_risk": 0.0, "itc_opportunity": round(g["total_tax"], 2), "priority": "low",
            "explanation": "", "action": "", "explained_by": "", "flags": [],
        })
    return results


def summarize(results: list, extra: dict) -> dict:
    books = [r for r in results if r["status"] != "not_in_books"]
    matched = [r for r in books if r["status"] == "matched"]
    risk_by_cause, risk_by_supplier = defaultdict(float), defaultdict(float)
    for r in results:
        if r["itc_at_risk"]:
            risk_by_cause[r["cause"]] += r["itc_at_risk"]
            risk_by_supplier[r["supplier_name"] or r["gstin"]] += r["itc_at_risk"]
    n = len(books)
    s = {
        "total_book_invoices": n,
        "matched": len(matched),
        "mismatch": sum(1 for r in results if r["status"] == "mismatch"),
        "not_in_2b": sum(1 for r in results if r["status"] == "not_in_2b"),
        "not_in_books": sum(1 for r in results if r["status"] == "not_in_books"),
        "auto_match_rate": round(len(matched) / n, 4) if n else 0.0,
        "itc_total_books": round(sum(r["book"]["total_tax"] for r in books), 2),
        "itc_matched": round(sum(r["book"]["total_tax"] for r in matched), 2),
        "itc_at_risk": round(sum(r["itc_at_risk"] for r in results), 2),
        "itc_opportunity": round(sum(r["itc_opportunity"] for r in results), 2),
        "cause_counts": dict(Counter(r["cause"] for r in results if r["status"] != "matched")),
        "risk_by_cause": {k: round(v, 2) for k, v in risk_by_cause.items()},
        "top_suppliers_at_risk": [{"supplier": k, "itc_at_risk": round(v, 2)} for k, v in sorted(risk_by_supplier.items(), key=lambda kv: -kv[1])[:5]],
    }
    s.update(extra)
    return s
