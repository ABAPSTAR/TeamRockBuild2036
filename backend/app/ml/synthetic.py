"""Synthetic GST invoices with known mismatch causes.

Used to (1) train the cause classifier, (2) generate the demo sample files, (3) benchmark the pipeline.
Real purchase registers / GSTR-2B files are NOT needed to run any of this.
"""
import copy
import random

from ..core.features import CAUSES, build_features
from ..core.normalize import gstin_checksum, norm_inv

STATE_CODES = ["23", "27", "24", "29", "07", "09", "33", "08"]
BUYER_STATE = "23"
RATES = [5, 12, 18, 28]
_ALNUM = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
NAMES = [
    "Sharma Steel Traders", "Annapurna Packaging", "Malwa Plastics", "Kaveri Industrial Supplies",
    "Narmada Chemicals", "Shree Balaji Logistics", "Vindhya Electricals", "Apex Fasteners",
    "Indore Print House", "Rajdhani Hardware", "Sunrise Lubricants", "Patel Office Solutions",
]
DEFAULT_MIX = {
    "matched": 0.60, "gstin_mismatch": 0.05, "period_difference": 0.08, "rate_error": 0.05,
    "amount_mismatch": 0.05, "invoice_no_typo": 0.05, "tax_type_mismatch": 0.04, "not_filed": 0.08,
}


def gen_gstin(rng, state=None, pan=None):
    pan = pan or "".join(rng.choices(_LETTERS, k=5)) + "".join(rng.choices("0123456789", k=4)) + rng.choice(_LETTERS)
    body = (state or rng.choice(STATE_CODES)) + pan + "1Z"
    return body + gstin_checksum(body)


def make_suppliers(rng, n=12):
    out = []
    for i in range(n):
        name = NAMES[i % len(NAMES)]
        state = BUYER_STATE if rng.random() < 0.6 else rng.choice([s for s in STATE_CODES if s != BUYER_STATE])
        slug = "".join(ch for ch in name.lower() if ch.isalnum())
        out.append({"name": name, "gstin": gen_gstin(rng, state), "state": state,
                    "prefix": "".join(w[0] for w in name.split()).upper()[:3], "email": f"accounts@{slug}.example"})
    return out


def _taxes(taxable, rate, inter):
    if inter:
        return 0.0, 0.0, round(taxable * rate / 100, 2)
    half = round(taxable * rate / 200, 2)
    return half, half, 0.0


def _finish(inv):
    inv["total_tax"] = round(inv["cgst"] + inv["sgst"] + inv["igst"], 2)
    inv["total_value"] = round(inv["taxable_value"] + inv["total_tax"], 2)
    return inv


def _date(rng, year=2025, month=None):
    month = month or rng.choice([4, 5, 6])
    return f"{year}-{month:02d}-{rng.randint(1, 28):02d}"


def base_invoice(rng, supplier, seq=None):
    taxable = round(rng.lognormvariate(10.5, 0.9), 2)
    taxable = min(max(taxable, 1500.0), 900000.0)
    rate = rng.choice(RATES)
    inter = supplier["state"] != BUYER_STATE
    cgst, sgst, igst = _taxes(taxable, rate, inter)
    seq = seq if seq is not None else rng.randint(1, 9999)
    date = _date(rng)
    return _finish({
        "gstin": supplier["gstin"], "supplier_name": supplier["name"],
        "invoice_no": f"{supplier['prefix']}/25-26/{seq:04d}", "invoice_date": date,
        "taxable_value": taxable, "cgst": cgst, "sgst": sgst, "igst": igst,
        "period": date[:7], "email": supplier["email"], "_rate": rate, "_inter": inter,
    })


def _shift_period(p, k):
    y, m = map(int, p.split("-"))
    idx = y * 12 + m - 1 + k
    return f"{idx // 12}-{idx % 12 + 1:02d}"


def _mutate_gstin(g, rng):
    if rng.random() < 0.5:  # different state registration of the same PAN (valid checksum)
        body = rng.choice([s for s in STATE_CODES if s != g[:2]]) + g[2:14]
        return body + gstin_checksum(body)
    chars = list(g)
    for _ in range(rng.choice([1, 2])):
        pos = rng.randrange(2, 14)
        chars[pos] = rng.choice(_ALNUM.replace(chars[pos], ""))
    return "".join(chars)


def _mutate_inv(s, rng):
    for _ in range(30):
        chars = list(s)
        idxs = [i for i, c in enumerate(chars) if c.isalnum()]
        mode = rng.choice(["swap", "sub", "drop", "o0"])
        if mode == "swap" and len(idxs) >= 2:
            k = rng.randrange(len(idxs) - 1)
            i, j = idxs[k], idxs[k + 1]
            chars[i], chars[j] = chars[j], chars[i]
        elif mode == "drop":
            del chars[rng.choice(idxs)]
        elif mode == "o0":
            for i in idxs:
                if chars[i] == "0":
                    chars[i] = "O"
                    break
        else:
            i = rng.choice(idxs)
            chars[i] = rng.choice(_ALNUM.replace(chars[i].upper(), ""))
        out = "".join(chars)
        if norm_inv(out) != norm_inv(s):
            return out
    return s + "1"


def _variant_inv(s, rng):
    """Formatting-only differences (case, separators) that must still count as a match."""
    return rng.choice([s.lower(), s.replace("/", "-"), s.replace("/", ""), s.replace("/", " ")])


def make_pair(cause, rng, book):
    """Returns (book, candidate) for a ground-truth cause. May modify a copy of the book side."""
    book = copy.deepcopy(book)
    if cause == "not_filed":
        return book, None
    cand = copy.deepcopy(book)
    cand["period"] = book["period"]
    if cause == "matched":
        if rng.random() < 0.4:
            cand["invoice_no"] = _variant_inv(cand["invoice_no"], rng)
        if rng.random() < 0.3:
            cand["supplier_name"] = cand["supplier_name"].upper() + rng.choice(["", " PVT LTD", " & CO"])
        for k in ("cgst", "sgst"):
            cand[k] = round(cand[k] + rng.choice([0, 0, 0, 0.01, -0.01, 0.4]), 2)
        if rng.random() < 0.15:
            cand["period"] = _shift_period(book["period"], -1)
    elif cause == "gstin_mismatch":
        side = cand if rng.random() < 0.5 else book
        side["gstin"] = _mutate_gstin(side["gstin"], rng)
    elif cause == "period_difference":
        cand["period"] = _shift_period(book["period"], rng.randint(1, 3))
    elif cause == "rate_error":
        r2 = rng.choice([r for r in RATES if r != book["_rate"]])
        cand["cgst"], cand["sgst"], cand["igst"] = _taxes(cand["taxable_value"], r2, book["_inter"])
        cand["_rate"] = r2
    elif cause == "amount_mismatch":
        f = rng.choice([rng.uniform(0.6, 0.97), rng.uniform(1.03, 1.4)])
        cand["taxable_value"] = round(book["taxable_value"] * f, 2)
        cand["cgst"], cand["sgst"], cand["igst"] = _taxes(cand["taxable_value"], book["_rate"], book["_inter"])
    elif cause == "invoice_no_typo":
        side = cand if rng.random() < 0.5 else book
        side["invoice_no"] = _mutate_inv(side["invoice_no"], rng)
    elif cause == "tax_type_mismatch":
        total = book["total_tax"]
        if book["igst"] > 0:
            cand["cgst"] = cand["sgst"] = round(total / 2, 2)
            cand["igst"] = 0.0
        else:
            cand["igst"], cand["cgst"], cand["sgst"] = total, 0.0, 0.0
    else:
        raise ValueError(cause)
    if cause in ("gstin_mismatch", "invoice_no_typo") and rng.random() < 0.3:
        d = int(cand["invoice_date"][-2:])
        cand["invoice_date"] = cand["invoice_date"][:-2] + f"{min(28, max(1, d + rng.randint(-2, 2))):02d}"
    return _finish(book), _finish(cand)


def make_dataset(n_per_class=1500, seed=42):
    rng = random.Random(seed)
    suppliers = make_suppliers(rng, 12)
    X, y = [], []
    for cause in CAUSES:
        for _ in range(n_per_class):
            b, c = make_pair(cause, rng, base_invoice(rng, rng.choice(suppliers)))
            X.append(build_features(b, c))
            y.append(cause)
    return X, y


def make_scenario(n=60, seed=7, mix=None, n_extra_2b=3):
    """Purchase register + GSTR-2B with known truth per book invoice (for demo files and benchmarking)."""
    rng = random.Random(seed)
    mix = mix or DEFAULT_MIX
    suppliers = make_suppliers(rng, 12)
    counters = {s["gstin"]: 0 for s in suppliers}
    causes = rng.choices(list(mix), weights=list(mix.values()), k=n)
    book, gst, truth = [], [], {}
    for i, cause in enumerate(causes):
        s = rng.choice(suppliers)
        counters[s["gstin"]] += 1
        b0 = base_invoice(rng, s, seq=counters[s["gstin"]])
        b, c = make_pair(cause, rng, b0)
        b["id"] = f"B-{i + 1:04d}"
        book.append(b)
        truth[b["id"]] = cause
        if c is not None:
            c["id"] = f"G-{i + 1:04d}"
            gst.append(c)
    for j in range(n_extra_2b):
        s = rng.choice(suppliers)
        counters[s["gstin"]] += 1
        e = base_invoice(rng, s, seq=5000 + counters[s["gstin"]] + j)
        e["id"] = f"G-X{j + 1:03d}"
        gst.append(e)
    rng.shuffle(gst)
    return book, gst, truth
