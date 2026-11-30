"""Notice Agent: summarises a GST notice, retrieves relevant provisions (TF-IDF RAG) and drafts a reply."""
import json
import logging
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .. import llm
from .law_corpus import DISCLAIMER, PROVISIONS

log = logging.getLogger("gst_copilot.notice")
_vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
_docs = [f"{p['title']} {p['keywords']} {p['text']}" for p in PROVISIONS]
_matrix = _vec.fit_transform(_docs)

TYPES = [
    ("Show cause notice (demand)", ["show cause", "drc-01", "section 73", "section 74", "74a", "demand"]),
    ("Scrutiny of returns", ["asmt-10", "scrutiny", "discrepanc"]),
    ("Return default", ["gstr-3b", "gstr-1", "not filed", "non-filing", "failure to file", "late fee"]),
    ("Registration related", ["cancellation of registration", "reg-17", "reg-31", "suspend"]),
]
CHECKLIST = {
    "Show cause notice (demand)": ["Copy of the notice and DRC-01 summary", "Invoice-wise reconciliation of books vs GSTR-2B for the period", "Supplier invoices and proof of payment", "Evidence of receipt of goods/services (e-way bills, transport receipts)", "Computation of tax and interest if you decide to pay under DRC-03"],
    "Scrutiny of returns": ["Copy of ASMT-10", "Reconciliation of GSTR-1, GSTR-3B and books for the period", "Explanations for each discrepancy listed", "Supporting invoices and credit notes"],
    "Return default": ["Filing acknowledgements (ARN) for the returns in question", "Proof of tax payment", "Late fee and interest computation"],
    "Registration related": ["Copy of the notice", "Proof of business address and operations", "Filed returns for the period"],
    "General notice": ["Copy of the notice", "Relevant returns and reconciliations", "Supporting documents for each point raised"],
}


def retrieve(query: str, k: int = 4) -> list:
    sims = cosine_similarity(_vec.transform([query]), _matrix)[0]
    ranked = sorted(range(len(PROVISIONS)), key=lambda i: -sims[i])[:k]
    return [{**{kk: PROVISIONS[i][kk] for kk in ("id", "source", "title", "text")}, "score": round(float(sims[i]), 3)} for i in ranked if sims[i] > 0]


def classify(text: str) -> str:
    low = text.lower()
    for name, keys in TYPES:
        if any(k in low for k in keys):
            return name
    return "General notice"


def key_facts(text: str) -> dict:
    def uniq(xs, n=6):
        return list(dict.fromkeys(xs))[:n]

    ref = re.search(r"(?:ref(?:erence)?\.?\s*(?:no\.?)?|arn|din)\s*[:\-]?\s*([A-Z0-9][A-Z0-9/\-]{5,})", text, re.I)
    days = re.search(r"within\s+(\d+)\s+days", text, re.I)
    return {
        "reference": ref.group(1) if ref else None,
        "gstins": uniq(re.findall(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b", text)),
        "sections": uniq(["Section " + s for s in re.findall(r"[Ss]ection\s+(\d+[A-Z]?(?:\(\d+\))?)", text)]),
        "forms": uniq(re.findall(r"\b(?:ASMT-\d+|DRC-\d+[A-Z]?|GSTR-\d+[A-Z]?|REG-\d+)\b", text)),
        "dates": uniq(re.findall(r"\b\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}\b", text)),
        "amounts": uniq(re.findall(r"(?:Rs\.?|INR|₹)\s*[\d,]+(?:\.\d+)?", text)),
        "periods": uniq(re.findall(r"\b20\d{2}-\d{2}\b", text)),
        "reply_within_days": int(days.group(1)) if days else None,
    }


def _fallback(kind, facts, company, provisions):
    bits = [f"{kind}"]
    if facts["reference"]:
        bits.append(f"reference {facts['reference']}")
    if facts["periods"]:
        bits.append("for " + ", ".join(facts["periods"][:2]))
    if facts["amounts"]:
        bits.append("mentioning " + ", ".join(facts["amounts"][:3]))
    if facts["reply_within_days"]:
        bits.append(f"reply due within {facts['reply_within_days']} days")
    summary = "; ".join(bits) + ". Automatic summary from pattern matching only; read the notice itself before replying."
    refs = "\n".join(f"  - {p['source']}: {p['title']}" for p in provisions) or "  - [add relevant provisions]"
    reply = (f"To,\nThe Proper Officer,\n[Office / Jurisdiction]\n\nSubject: Reply to {kind.lower()}"
             f"{' (Ref: ' + facts['reference'] + ')' if facts['reference'] else ''}\n\nRespected Sir/Madam,\n\n"
             f"We, {company}, acknowledge receipt of the above notice and submit our reply as follows.\n\n"
             "1. Facts: [state the facts of the case briefly]\n2. Our submissions on each point raised: [respond point by point]\n"
             "3. Reconciliation and supporting documents are enclosed as annexures.\n"
             f"4. Provisions we rely on (to be verified):\n{refs}\n\n"
             "We request that the notice be dropped or, in the alternative, that we be granted a personal hearing before any order is passed.\n\n"
             "Yours faithfully,\n[Authorised signatory]\n" + company)
    return summary, reply, ["Fill every [bracketed] placeholder", "Verify all section references against the current law"]


_SYSTEM = (
    "You assist an Indian MSME's accountant in preparing a reply to a GST notice. Use ONLY the provisions supplied for legal references; "
    "if something needs a provision not supplied, write [VERIFY: ...]. Never invent facts, amounts, dates or document names; use [bracketed placeholders] "
    "for anything not in the notice. Respond with ONLY a JSON object: "
    '{"summary": "3-4 sentence plain-language summary of what the notice alleges and what is due", '
    '"draft_reply": "a formal reply letter", "missing_info": ["items the user must supply before sending"]}'
)


def analyze_notice(text: str, company: str) -> dict:
    kind = classify(text)
    facts = key_facts(text)
    provisions = retrieve(f"{kind} {text[:3000]}")
    summary = reply = None
    missing = []
    used_llm = False
    if llm.available():
        try:
            ctx = json.dumps([{k: p[k] for k in ("source", "title", "text")} for p in provisions])
            d = llm.complete_json(_SYSTEM, f"Company: {company}\nNotice type guess: {kind}\n\nPROVISIONS:\n{ctx}\n\nNOTICE TEXT:\n{text[:12000]}", max_tokens=3500)
            summary, reply = str(d["summary"]), str(d["draft_reply"])
            missing = [str(x) for x in d.get("missing_info", [])][:10]
            used_llm = True
        except Exception as e:
            log.warning("LLM notice draft failed (%s); using template", e)
    if not used_llm:
        summary, reply, missing = _fallback(kind, facts, company, provisions)
    return {"notice_type": kind, "key_facts": facts, "summary": summary, "draft_reply": reply, "missing_info": missing,
            "provisions": provisions, "checklist": CHECKLIST.get(kind, CHECKLIST["General notice"]),
            "drafted_by": "llm" if used_llm else "template", "disclaimer": DISCLAIMER}
