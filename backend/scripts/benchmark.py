"""Measure the pipeline on synthetic data with known truth (no LLM calls).  Run from backend/:  python scripts/benchmark.py 2000

Use these numbers on the benchmarking slide ONLY with the caveat that data is synthetic.
"""
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.core.reconcile import reconcile  # noqa: E402
from app.ml.classifier import model_loaded  # noqa: E402
from app.ml.synthetic import make_scenario  # noqa: E402


def main(n=2000):
    book, gst, truth = make_scenario(n, seed=123, n_extra_2b=max(3, n // 50))
    times = []
    for _ in range(3):
        t0 = time.perf_counter()
        res = reconcile(book, gst)
        times.append(time.perf_counter() - t0)
    by_id = {r["id"]: r for r in res}
    exc = [i for i, c in truth.items() if c != "matched"]
    correct_all = sum(1 for i, c in truth.items() if by_id[i]["cause"] == c)
    correct_exc = sum(1 for i in exc if by_id[i]["cause"] == truth[i])
    auto = sum(1 for r in res if r["status"] == "matched")
    print(f"ML model loaded: {model_loaded()}")
    print(f"Invoices: {n} books / {len(gst)} GSTR-2B rows, {len(exc)} true exceptions")
    print(f"Auto-match rate (matched without LLM/human): {auto / n:.1%}  (true matched share: {1 - len(exc) / n:.1%})")
    print(f"Cause accuracy, all invoices: {correct_all / n:.1%}")
    print(f"Cause accuracy, exceptions only: {correct_exc / max(1, len(exc)):.1%}")
    print(f"Reconcile time (median of 3): {statistics.median(times) * 1000:.0f} ms")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2000)
