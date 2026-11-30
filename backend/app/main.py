"""GST Copilot API (FastAPI).  Run: uvicorn app.main:app --reload"""
import csv
import io
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pypdf import PdfReader
from sqlalchemy import desc
from sqlalchemy.orm import Session

from . import llm
from .agents.comms import send_email
from .agents.graph import run_pipeline
from .agents.notice import analyze_notice
from .config import settings
from .db import Action, Audit, Run, SessionLocal, init_db, log_audit
from .ml.classifier import model_loaded


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    model_loaded()  # warm the model
    yield


app = FastAPI(title="GST Copilot API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_origin_regex=settings.CORS_ORIGIN_REGEX,
    allow_methods=["*"], allow_headers=["*"],
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _read(up: UploadFile) -> bytes:
    data = up.file.read()
    if len(data) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"{up.filename} is larger than {settings.MAX_UPLOAD_MB} MB")
    return data


def _action_out(a: Action) -> dict:
    return {"id": a.id, "run_id": a.run_id, "kind": a.kind, "supplier": a.supplier, "gstin": a.gstin, "to_email": a.to_email or "",
            "subject": a.subject, "body": a.body, "status": a.status, "meta": a.meta or {},
            "created_at": a.created_at.isoformat() if a.created_at else None, "updated_at": a.updated_at.isoformat() if a.updated_at else None}


def _run_out(r: Run, full: bool = True) -> dict:
    out = {"id": r.id, "created_at": r.created_at.isoformat(), "name": r.name, "summary": r.summary}
    if full:
        out["results"] = r.results
    return out


def _execute(db: Session, purchase_files: list, gstr2b: tuple, company: str, label: str) -> dict:
    try:
        out = run_pipeline(purchase_files, gstr2b, company)
    except ValueError as e:
        raise HTTPException(400, str(e))
    run = Run(name=label, summary=out["summary"], results=out["results"])
    db.add(run)
    db.flush()
    for d in out["drafts"]:
        db.add(Action(run_id=run.id, kind="supplier_email", status="pending", **d))
    log_audit(db, "run_created", {"run_id": run.id, "files": [n for n, _ in purchase_files] + [gstr2b[0]],
                                  "invoices": out["summary"]["total_book_invoices"], "itc_at_risk": out["summary"]["itc_at_risk"],
                                  "llm_used": out["summary"].get("llm_used", False)})
    if out["drafts"]:
        log_audit(db, "supplier_emails_drafted", {"run_id": run.id, "count": len(out["drafts"])}, actor="comms_agent")
    db.commit()
    return _run_out(run)


@app.get("/api/health")
def health():
    return {"status": "ok", "llm_available": llm.available(), "ml_model_loaded": model_loaded()}


@app.post("/api/reconcile")
def reconcile_files(
    purchase_files: List[UploadFile] = File(...), gstr2b_file: UploadFile = File(...),
    company_name: str = Form(""), db: Session = Depends(get_db),
):
    files = [(f.filename or "purchase", _read(f)) for f in purchase_files]
    return _execute(db, files, (gstr2b_file.filename or "gstr2b", _read(gstr2b_file)), company_name.strip(), company_name.strip() or "Reconciliation")


@app.post("/api/reconcile/sample")
def reconcile_sample(db: Session = Depends(get_db)):
    p, g = settings.SAMPLE_DIR / "purchase_register.csv", settings.SAMPLE_DIR / "gstr2b.csv"
    if not p.exists() or not g.exists():
        raise HTTPException(500, "Sample files missing. Run: python scripts/make_sample_data.py")
    return _execute(db, [(p.name, p.read_bytes())], (g.name, g.read_bytes()), "Sample Traders Pvt Ltd", "Sample data")


@app.get("/api/runs")
def list_runs(db: Session = Depends(get_db)):
    return [_run_out(r, full=False) for r in db.query(Run).order_by(desc(Run.id)).limit(30).all()]


@app.get("/api/runs/{run_id}")
def get_run(run_id: int, db: Session = Depends(get_db)):
    r = db.get(Run, run_id)
    if not r:
        raise HTTPException(404, "Run not found")
    return _run_out(r)


@app.get("/api/runs/{run_id}/export.csv")
def export_run(run_id: int, db: Session = Depends(get_db)):
    r = db.get(Run, run_id)
    if not r:
        raise HTTPException(404, "Run not found")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "status", "cause", "confidence", "supplier", "gstin", "invoice_no", "invoice_date", "book_taxable", "book_tax",
                "gstr2b_taxable", "gstr2b_tax", "itc_at_risk", "itc_opportunity", "priority", "explanation", "action"])
    for x in r.results:
        b, g = x.get("book") or {}, x.get("gstr2b") or {}
        w.writerow([x["id"], x["status"], x["cause"], x["confidence"], x["supplier_name"], x["gstin"], x["invoice_no"], x["invoice_date"],
                    b.get("taxable_value", ""), b.get("total_tax", ""), g.get("taxable_value", ""), g.get("total_tax", ""),
                    x["itc_at_risk"], x["itc_opportunity"], x["priority"], x["explanation"], x["action"]])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="gst-reconciliation-run-{run_id}.csv"'})


@app.get("/api/actions")
def list_actions(status: Optional[str] = None, run_id: Optional[int] = None, db: Session = Depends(get_db)):
    q = db.query(Action)
    if status:
        q = q.filter(Action.status == status)
    if run_id:
        q = q.filter(Action.run_id == run_id)
    return [_action_out(a) for a in q.order_by(desc(Action.id)).limit(200).all()]


def _get_action(db: Session, action_id: int) -> Action:
    a = db.get(Action, action_id)
    if not a:
        raise HTTPException(404, "Action not found")
    return a


@app.patch("/api/actions/{action_id}")
def edit_action(action_id: int, payload: dict, db: Session = Depends(get_db)):
    a = _get_action(db, action_id)
    if a.status != "pending":
        raise HTTPException(409, f"Action is already {a.status}")
    for k in ("to_email", "subject", "body"):
        if k in payload and isinstance(payload[k], str):
            setattr(a, k, payload[k])
    log_audit(db, "action_edited", {"action_id": a.id, "kind": a.kind}, actor="user")
    db.commit()
    return _action_out(a)


@app.post("/api/actions/{action_id}/approve")
def approve_action(action_id: int, db: Session = Depends(get_db)):
    a = _get_action(db, action_id)
    if a.status != "pending":
        raise HTTPException(409, f"Action is already {a.status}")
    sent, msg = (send_email(a.to_email or "", a.subject, a.body) if a.kind == "supplier_email" else (False, "Approved. Notice replies are never filed automatically: copy the final text into the GST portal or send it yourself."))
    a.status = "approved"
    log_audit(db, "action_approved", {"action_id": a.id, "kind": a.kind, "sent": sent, "message": msg}, actor="user")
    db.commit()
    return {"action": _action_out(a), "sent": sent, "message": msg}


@app.post("/api/actions/{action_id}/reject")
def reject_action(action_id: int, db: Session = Depends(get_db)):
    a = _get_action(db, action_id)
    if a.status != "pending":
        raise HTTPException(409, f"Action is already {a.status}")
    a.status = "rejected"
    log_audit(db, "action_rejected", {"action_id": a.id, "kind": a.kind}, actor="user")
    db.commit()
    return {"action": _action_out(a)}


@app.post("/api/notice")
def notice(text: str = Form(""), company_name: str = Form(""), file: Optional[UploadFile] = File(None), db: Session = Depends(get_db)):
    body = text.strip()
    if file is not None and file.filename:
        data = _read(file)
        name = file.filename.lower()
        try:
            if name.endswith(".pdf"):
                import io as _io
                body = "\n".join((p.extract_text() or "") for p in PdfReader(_io.BytesIO(data)).pages).strip()
            elif name.endswith((".txt", ".md")):
                body = data.decode("utf-8", errors="ignore").strip()
            else:
                raise HTTPException(400, "Upload a text-based PDF or .txt file, or paste the notice text")
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(400, f"Could not read {file.filename}: {e}")
        if not body:
            raise HTTPException(400, "No text found in the file (scanned PDFs are not supported). Paste the notice text instead.")
    if len(body) < 40:
        raise HTTPException(400, "Paste the notice text or upload a text-based PDF.")
    company = company_name.strip() or "[Your Company Name]"
    result = analyze_notice(body, company)
    action = Action(kind="notice_reply", supplier=result["notice_type"], gstin=(result["key_facts"]["gstins"] or [""])[0], status="pending",
                    subject=f"Draft reply: {result['notice_type']}" + (f" ({result['key_facts']['reference']})" if result["key_facts"]["reference"] else ""),
                    body=result["draft_reply"], meta={"drafted_by": result["drafted_by"]})
    db.add(action)
    db.flush()
    log_audit(db, "notice_drafted", {"action_id": action.id, "notice_type": result["notice_type"], "drafted_by": result["drafted_by"]}, actor="notice_agent")
    db.commit()
    result["action_id"] = action.id
    return result


@app.get("/api/audit")
def audit(limit: int = 100, db: Session = Depends(get_db)):
    rows = db.query(Audit).order_by(desc(Audit.id)).limit(min(limit, 500)).all()
    return [{"id": r.id, "ts": r.ts.isoformat() if r.ts else None, "actor": r.actor, "event": r.event, "detail": r.detail or {}} for r in rows]
