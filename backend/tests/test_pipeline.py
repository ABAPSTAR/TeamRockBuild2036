import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from app.agents.notice import analyze_notice  # noqa: E402
from app.core.normalize import gstin_valid  # noqa: E402
from app.core.reconcile import reconcile  # noqa: E402
from app.ml.synthetic import make_scenario  # noqa: E402


def test_gstin_checksum_known_values():
    assert gstin_valid("27AAPFU0939F1ZV")
    assert not gstin_valid("27AAPFU0939F1ZX")


def test_reconcile_recovers_ground_truth():
    book, gst, truth = make_scenario(200, seed=11)
    res = {r["id"]: r for r in reconcile(book, gst)}
    wrong = [(i, res[i]["cause"], c) for i, c in truth.items() if res[i]["cause"] != c]
    assert len(wrong) <= 4, wrong


def test_notice_fallback_without_llm():
    out = analyze_notice("Show Cause Notice under Section 73 CGST Act, Ref No: ZD2704250012345. Reply within 30 days. Wrongly availed ITC Rs. 1,25,000 for 2024-25.", "Test Co")
    assert out["notice_type"].startswith("Show cause") and out["provisions"] and "[" in out["draft_reply"]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 't.db'}")
    for m in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
        del sys.modules[m]
    from app.main import app
    with TestClient(app) as c:
        yield c


def test_api_flow(client):
    assert client.get("/api/health").json()["status"] == "ok"
    run = client.post("/api/reconcile/sample").json()
    s = run["summary"]
    assert s["total_book_invoices"] > 0 and s["matched"] > 0 and s["itc_at_risk"] > 0
    assert all(r["explanation"] for r in run["results"] if r["status"] != "matched")
    assert client.get(f"/api/runs/{run['id']}").status_code == 200
    assert client.get(f"/api/runs/{run['id']}/export.csv").text.startswith("id,status")
    acts = client.get("/api/actions?status=pending").json()
    assert acts
    a = acts[0]
    assert client.patch(f"/api/actions/{a['id']}", json={"to_email": "x@example.com"}).json()["to_email"] == "x@example.com"
    r = client.post(f"/api/actions/{a['id']}/approve").json()
    assert r["action"]["status"] == "approved" and r["sent"] is False
    assert client.post(f"/api/actions/{a['id']}/approve").status_code == 409
    n = client.post("/api/notice", data={"text": "Show Cause Notice DRC-01 under Section 73. Reply within 30 days. Wrongly availed ITC of Rs. 50,000 for 2024-25 as per GSTR-2B."}).json()
    assert n["action_id"] and n["draft_reply"]
    events = [e["event"] for e in client.get("/api/audit").json()]
    assert {"run_created", "action_approved", "notice_drafted"} <= set(events)


def test_bad_upload_gives_clear_error(client):
    r = client.post("/api/reconcile", files=[("purchase_files", ("p.csv", b"a,b\n1,2\n")), ("gstr2b_file", ("g.csv", b"a,b\n1,2\n"))])
    assert r.status_code == 400 and "header" in r.json()["detail"].lower()
