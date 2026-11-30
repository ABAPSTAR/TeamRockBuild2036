"""Train the mismatch-cause classifier on synthetic data.

    cd backend && python -m app.ml.train                # writes models/cause_classifier.joblib
    python -m app.ml.train --n-per-class 3000 --seed 1

Run it locally or in Google Colab (see notebooks/train_model_colab.ipynb), then commit the .joblib file.
"""
import argparse
import json
import time

import joblib
import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

from ..config import settings
from ..core.features import CAUSES, FEATURES
from .synthetic import make_dataset


def main(n_per_class=1500, seed=42, out=None):
    out = out or settings.MODEL_PATH
    t0 = time.time()
    X, y = make_dataset(n_per_class, seed)
    X, y = np.array(X, dtype=float), np.array(y)
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.25, stratify=y, random_state=seed)
    model = RandomForestClassifier(n_estimators=250, max_depth=14, min_samples_leaf=2, n_jobs=-1, random_state=seed)
    model.fit(Xtr, ytr)
    pred = model.predict(Xte)
    acc = float(accuracy_score(yte, pred))
    report = classification_report(yte, pred, output_dict=True, zero_division=0)
    cm = confusion_matrix(yte, pred, labels=CAUSES).tolist()
    metrics = {
        "trained_on": "synthetic", "n_train": int(len(Xtr)), "n_test": int(len(Xte)),
        "accuracy": round(acc, 4), "per_class_f1": {c: round(report[c]["f1-score"], 4) for c in CAUSES},
        "labels": CAUSES, "confusion_matrix": cm, "sklearn_version": sklearn.__version__,
        "feature_importance": {f: round(float(v), 4) for f, v in zip(FEATURES, model.feature_importances_)},
        "seconds": round(time.time() - t0, 1),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "features": FEATURES, "classes": list(model.classes_),
                 "sklearn_version": sklearn.__version__, "metrics": metrics}, out, compress=3)
    (out.parent / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"Hold-out accuracy on SYNTHETIC data: {acc:.4f}")
    print(classification_report(yte, pred, zero_division=0))
    print(f"Saved {out} ({out.stat().st_size / 1024:.0f} KB) and metrics.json")
    return metrics


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-per-class", type=int, default=1500)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    main(a.n_per_class, a.seed)
