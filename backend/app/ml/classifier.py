"""Loads the trained mismatch-cause classifier (models/cause_classifier.joblib) with a rule-based fallback."""
import logging

import joblib

from ..config import settings
from ..core.features import FEATURES

log = logging.getLogger("gst_copilot.ml")
_bundle = None
_tried = False


def load():
    global _bundle, _tried
    if _tried:
        return _bundle
    _tried = True
    try:
        if settings.MODEL_PATH.exists():
            b = joblib.load(settings.MODEL_PATH)
            if b.get("features") == FEATURES:
                _bundle = b
            else:
                log.warning("Model feature list does not match code; falling back to rules")
        else:
            log.warning("No model file at %s; falling back to rules", settings.MODEL_PATH)
    except Exception as e:  # corrupt file, sklearn version mismatch, ...
        log.warning("Could not load model (%s); falling back to rules", e)
    return _bundle


def model_loaded() -> bool:
    return load() is not None


def rule_cause(f) -> str:
    d = dict(zip(FEATURES, f))
    if not d["has_candidate"]:
        return "not_filed"
    if d["gstin_exact"] == 0:
        return "gstin_mismatch"
    if d["inv_exact_norm"] == 0:
        return "invoice_no_typo"
    if d["period_gap_months"] > 0:
        return "period_difference"
    if d["taxable_diff_pct"] >= 0.005:
        return "amount_mismatch"
    if d["same_tax_type"] == 0:
        return "tax_type_mismatch"
    if d["rate_diff"] > 0.005 or d["tax_diff_pct"] > 0.005:
        return "rate_error"
    return "matched"


def predict_causes(X: list) -> list:
    """Returns [(cause, confidence)] for each feature vector."""
    if not X:
        return []
    b = load()
    if b is None:
        return [(rule_cause(x), 0.6) for x in X]
    proba = b["model"].predict_proba(X)
    classes = b["model"].classes_
    out = []
    for row in proba:
        k = int(row.argmax())
        out.append((str(classes[k]), float(row[k])))
    return out
