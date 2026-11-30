"""Agent orchestration with LangGraph: extract -> reconcile -> reason -> comms -> finalize."""
import time
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from .. import llm
from ..core.reconcile import reconcile, summarize
from ..ml.classifier import model_loaded
from .comms import build_supplier_drafts
from .extraction import extract_gstr2b, extract_purchases
from .reasoning import explain_results


class State(TypedDict, total=False):
    purchase_files: list
    gstr2b_file: tuple
    company_name: str
    book: list
    gst: list
    notes: list
    results: list
    llm_info: dict
    drafts: list
    summary: dict
    t: dict


def _lap(s: State, name: str, t0: float) -> dict:
    t = dict(s.get("t") or {})
    t[name] = round((time.perf_counter() - t0) * 1000, 1)
    return t


def n_extract(s: State) -> dict:
    t0 = time.perf_counter()
    book, notes = extract_purchases(s["purchase_files"])
    gst = extract_gstr2b(*s["gstr2b_file"])
    notes.append(f"{s['gstr2b_file'][0]}: {len(gst)} GSTR-2B invoices read")
    return {"book": book, "gst": gst, "notes": notes, "t": _lap(s, "extract_ms", t0)}


def n_reconcile(s: State) -> dict:
    t0 = time.perf_counter()
    return {"results": reconcile(s["book"], s["gst"]), "t": _lap(s, "reconcile_ms", t0)}


def n_reason(s: State) -> dict:
    t0 = time.perf_counter()
    return {"llm_info": explain_results(s["results"]), "t": _lap(s, "reason_ms", t0)}


def n_comms(s: State) -> dict:
    t0 = time.perf_counter()
    return {"drafts": build_supplier_drafts(s["results"], s.get("company_name") or "[Your Company Name]"), "t": _lap(s, "comms_ms", t0)}


def n_finalize(s: State) -> dict:
    t = s.get("t") or {}
    extra = {
        "elapsed_ms": round(sum(t.values()), 1), "timings_ms": t, "notes": s.get("notes", []),
        "ml_model_loaded": model_loaded(), "llm_available": llm.available(), **(s.get("llm_info") or {}),
        "supplier_drafts": len(s.get("drafts") or []),
    }
    return {"summary": summarize(s["results"], extra)}


def _build():
    g = StateGraph(State)
    for name, fn in (("extract", n_extract), ("reconcile", n_reconcile), ("reason", n_reason), ("comms", n_comms), ("finalize", n_finalize)):
        g.add_node(name, fn)
    g.add_edge(START, "extract")
    g.add_edge("extract", "reconcile")
    g.add_edge("reconcile", "reason")
    g.add_edge("reason", "comms")
    g.add_edge("comms", "finalize")
    g.add_edge("finalize", END)
    return g.compile()


_graph = _build()


def run_pipeline(purchase_files: list, gstr2b_file: tuple, company_name: str = "") -> dict[str, Any]:
    out = _graph.invoke({"purchase_files": purchase_files, "gstr2b_file": gstr2b_file, "company_name": company_name, "t": {}})
    return {"results": out["results"], "summary": out["summary"], "drafts": out["drafts"]}
