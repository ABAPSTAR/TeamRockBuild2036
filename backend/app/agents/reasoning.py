"""Reasoning Agent: plain-language explanation + next action for every exception (LLM when available, else templates)."""
import json
import logging

from .. import llm
from ..config import settings

log = logging.getLogger("gst_copilot.reasoning")


def inr(x) -> str:
    return "₹{:,.2f}".format(x or 0)


def _heads(b) -> str:
    parts = [f"{n} {inr(b[k])}" for n, k in (("CGST", "cgst"), ("SGST", "sgst"), ("IGST", "igst")) if b[k]]
    return " + ".join(parts) or "no tax"


def template_explain(r: dict):
    b, g, cause = r["book"], r["gstr2b"], r["cause"]
    sup = r["supplier_name"] or r["gstin"]
    inv = r["invoice_no"]
    if cause == "not_filed":
        return (f"Invoice {inv} from {sup} ({inr(b['total_tax'])} tax) is in your books but missing from GSTR-2B. "
                "The supplier has probably not filed GSTR-1/IFF for this period or has not reported this invoice.",
                "Ask the supplier to report it; hold the ITC claim until it appears in GSTR-2B.")
    if cause == "gstin_mismatch":
        return (f"Invoice {inv} appears in GSTR-2B under GSTIN {g['gstin']}, but your books have {b['gstin']}. "
                "One side has the wrong GSTIN (or a different state registration of the same PAN).",
                "Check the GSTIN printed on the tax invoice; if the supplier is wrong, ask them to amend it in GSTR-1.")
    if cause == "period_difference":
        return (f"Invoice {inv} is booked for {b['period']} but the supplier reported it in {g['period']}, so it is not in GSTR-2B for the period you are claiming.",
                "Claim the ITC in the period it shows in GSTR-2B, and check it is within the Section 16(4) deadline.")
    if cause == "rate_error":
        return (f"Taxable value matches ({inr(b['taxable_value'])}) but tax differs: books {inr(b['total_tax'])} vs GSTR-2B {inr(g['total_tax'])}. "
                "One side applied a different GST rate.",
                "Verify the HSN/SAC and rate on the invoice; claim only what GSTR-2B shows until the supplier corrects it.")
    if cause == "amount_mismatch":
        return (f"Taxable value differs: books {inr(b['taxable_value'])} vs GSTR-2B {inr(g['taxable_value'])}. "
                "Common reasons are a discount or credit note not reflected on one side, or a data-entry error.",
                "Compare against the original invoice and any credit/debit notes; correct your books or ask the supplier to amend.")
    if cause == "invoice_no_typo":
        return (f"GSTR-2B has invoice number {g['invoice_no']} where your books have {inv}. Supplier, date and amounts line up, so this looks like a typing difference.",
                "Confirm the number on the invoice; fix your register or ask the supplier to amend.")
    if cause == "tax_type_mismatch":
        return (f"Total tax agrees but the tax heads differ: books show {_heads(b)}, GSTR-2B shows {_heads(g)}. This usually means a wrong place of supply (IGST vs CGST+SGST).",
                "Confirm the place of supply with the supplier; they may need to amend the invoice.")
    if cause == "not_in_books":
        return (f"GSTR-2B lists invoice {inv} from {sup} with {inr(g['total_tax'])} tax that is not in your purchase register.",
                "Check whether the goods/services were received; if so, record the purchase so the ITC can be claimed.")
    return ("Needs manual review.", "Compare with the original invoice.")


def _payload(r):
    return {"id": r["id"], "ml_cause": r["cause"], "confidence": r["confidence"], "supplier": r["supplier_name"],
            "book": r["book"], "gstr2b": r["gstr2b"]}


_SYSTEM = (
    "You are the Reasoning Agent in a GST reconciliation tool for Indian MSME accountants. For each item you get the invoice from "
    "the purchase register ('book'), the closest GSTR-2B entry ('gstr2b', may be null) and a candidate cause from a classifier. "
    "Write a plain-language explanation (max 2 sentences) that cites the concrete differences in the data, and one concrete next "
    "action (max 1 sentence). Do not state legal conclusions and do not invent facts. Respond with ONLY a JSON array: "
    '[{"id": "...", "explanation": "...", "action": "..."}]'
)


def explain_results(results: list) -> dict:
    items = [r for r in results if r["status"] != "matched"]
    info = {"llm_used": False, "llm_calls": 0, "llm_errors": 0, "explained_by_llm": 0, "explained_by_template": 0}
    by_id = {}
    if items and llm.available():
        todo = sorted(items, key=lambda r: -r["itc_at_risk"])[: settings.MAX_LLM_EXCEPTIONS]
        for i in range(0, len(todo), 12):
            batch = todo[i:i + 12]
            try:
                info["llm_calls"] += 1
                data = llm.complete_json(_SYSTEM, json.dumps([_payload(r) for r in batch], default=str), max_tokens=3500)
                for d in data if isinstance(data, list) else []:
                    if isinstance(d, dict) and d.get("id") and d.get("explanation"):
                        by_id[d["id"]] = (str(d["explanation"]), str(d.get("action") or ""))
                info["llm_used"] = True
            except Exception as e:  # network, auth, bad JSON -> templates for this batch
                info["llm_errors"] += 1
                log.warning("LLM reasoning batch failed: %s", e)
    for r in items:
        if r["id"] in by_id:
            r["explanation"], r["action"] = by_id[r["id"]]
            r["explained_by"] = "llm"
            info["explained_by_llm"] += 1
        else:
            r["explanation"], r["action"] = template_explain(r)
            r["explained_by"] = "template"
            info["explained_by_template"] += 1
    return info
