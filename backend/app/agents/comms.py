"""Comms Agent: drafts supplier follow-up emails (needs human approval before sending)."""
import logging
import smtplib
from collections import defaultdict
from email.message import EmailMessage

from .. import llm
from ..config import settings
from .reasoning import inr

log = logging.getLogger("gst_copilot.comms")

ASK = {
    "not_filed": "is not reflected in our GSTR-2B. Please confirm that it has been reported in your GSTR-1/IFF, or file it if pending.",
    "gstin_mismatch": "appears against a different GSTIN in GSTR-2B. Please confirm the correct GSTIN and amend it in your GSTR-1 if needed.",
    "period_difference": "was reported in a later return period than the invoice date. Please confirm the period it was filed in.",
    "rate_error": "shows a different tax amount in GSTR-2B. Please confirm the GST rate applied and amend if required.",
    "amount_mismatch": "shows a different taxable value in GSTR-2B. Please confirm the invoice value, including any credit/debit notes.",
    "invoice_no_typo": "appears under a slightly different invoice number in GSTR-2B. Please confirm the correct number.",
    "tax_type_mismatch": "shows a different tax head (IGST vs CGST+SGST) in GSTR-2B. Please confirm the place of supply and amend if required.",
}


def _line(r):
    return f"- Invoice {r['invoice_no']} dated {r['invoice_date'] or 'n/a'}, taxable value {inr(r['book']['taxable_value'])}, tax {inr(r['book']['total_tax'])}: {ASK.get(r['cause'], 'needs review.')}"


def _template_body(sup, company, rows):
    return (f"Dear {sup} team,\n\nDuring our GST reconciliation we found the following invoice(s) that do not match our GSTR-2B:\n\n"
            + "\n".join(_line(r) for r in rows)
            + "\n\nCould you please check and correct these at your end so that the credit becomes available to us? "
              "Please reply with the corrected details or filing acknowledgement.\n\nThank you,\n" + company)


def _llm_body(sup, company, rows):
    table = "\n".join(_line(r) for r in rows)
    text = llm.complete(
        "You write short, polite, professional emails from an MSME accounts team to a supplier about GST invoice mismatches. "
        "Plain text only, no subject line. Mention every invoice number exactly as given. Do not invent facts, amounts or deadlines.",
        f"Supplier: {sup}\nOur company: {company}\nMismatches:\n{table}", max_tokens=900)
    if not all(r["invoice_no"] in text for r in rows):  # guard against dropped/garbled invoice numbers
        raise ValueError("LLM draft omitted an invoice number")
    return text.strip()


def build_supplier_drafts(results: list, company: str) -> list:
    groups = defaultdict(list)
    for r in results:
        if r["status"] in ("mismatch", "not_in_2b") and r.get("book"):
            groups[r["gstin"]].append(r)
    drafts = []
    for gstin, rows in groups.items():
        rows.sort(key=lambda r: -r["itc_at_risk"])
        sup = rows[0]["supplier_name"] or gstin
        try:
            body = _llm_body(sup, company, rows) if llm.available() else _template_body(sup, company, rows)
        except Exception as e:
            log.warning("LLM email draft failed (%s); using template", e)
            body = _template_body(sup, company, rows)
        drafts.append({
            "supplier": sup, "gstin": gstin, "to_email": next((r["email"] for r in rows if r.get("email")), ""),
            "subject": f"GST reconciliation: {len(rows)} invoice(s) need your attention",
            "body": body, "meta": {"invoice_ids": [r["id"] for r in rows], "itc_at_risk": round(sum(r["itc_at_risk"] for r in rows), 2)},
        })
    drafts.sort(key=lambda d: -d["meta"]["itc_at_risk"])
    return drafts


def send_email(to: str, subject: str, body: str):
    """Returns (sent, message). Never raises."""
    if not settings.SMTP_HOST:
        return False, "Approved. Email not sent because SMTP is not configured; copy the draft into your mail client."
    if not to:
        return False, "Approved, but no recipient email address was set."
    try:
        msg = EmailMessage()
        msg["From"] = settings.SMTP_FROM or settings.SMTP_USER
        msg["To"], msg["Subject"] = to, subject
        msg.set_content(body)
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20) as s:
            s.starttls()
            if settings.SMTP_USER:
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            s.send_message(msg)
        return True, f"Email sent to {to}."
    except Exception as e:
        log.warning("SMTP send failed: %s", e)
        return False, f"Approved, but sending failed: {e}"
