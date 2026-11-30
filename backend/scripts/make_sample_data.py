"""Generate demo files: sample_data/purchase_register.csv and sample_data/gstr2b.csv  (run from backend/)."""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.ml.synthetic import make_scenario  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "sample_data"


def main(n=60, seed=7):
    book, gst, truth = make_scenario(n, seed)
    OUT.mkdir(exist_ok=True)
    with open(OUT / "purchase_register.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["GSTIN", "Supplier Name", "Invoice Number", "Invoice Date", "Taxable Value", "CGST", "SGST", "IGST", "Invoice Value", "Supplier Email"])
        for r in book:
            w.writerow([r["gstin"], r["supplier_name"], r["invoice_no"], r["invoice_date"], r["taxable_value"], r["cgst"], r["sgst"], r["igst"], r["total_value"], r["email"]])
    with open(OUT / "gstr2b.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["GSTIN of Supplier", "Trade Name", "Invoice Number", "Invoice Date", "Taxable Value", "Central Tax", "State/UT Tax", "Integrated Tax", "Invoice Value", "Return Period"])
        for r in gst:
            w.writerow([r["gstin"], r["supplier_name"], r["invoice_no"], r["invoice_date"], r["taxable_value"], r["cgst"], r["sgst"], r["igst"], r["total_value"], r["period"]])
    print(f"Wrote {len(book)} purchase rows and {len(gst)} GSTR-2B rows to {OUT}")


if __name__ == "__main__":
    main()
