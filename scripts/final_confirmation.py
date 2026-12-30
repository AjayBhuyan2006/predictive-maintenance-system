"""
One-time confirmation of the packaged (tuned) model on the held-out test set.

The model and thresholds are frozen before this runs, and nothing is changed because of the result.
The test set was used once before, for the untuned baseline, so it is not completely unseen by the project.
"""

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, confusion_matrix, roc_auc_score

from ml import load_model, predict_failure

OUT = ROOT / "artifacts" / "evaluation" / "tuned_model_test_results.json"
TARGET, MODES = "Machine failure", ["TWF", "HDF", "PWF", "OSF", "RNF"]


def measure(y, alert):
    tn, fp, fn, tp = (int(v) for v in confusion_matrix(y, alert, labels=[0, 1]).ravel())
    precision, recall = tp / (tp + fp) if tp + fp else 0.0, tp / (tp + fn)
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": round(precision, 4), "recall": round(recall, 4),
            "f1": round(2 * tp / (2 * tp + fp + fn), 4), "f2": round(5 * tp / (5 * tp + 4 * fn + fp), 4)}


def main():
    if OUT.exists():
        sys.exit(f"{OUT.name} already exists: the confirmation is run once.")
    model = load_model()
    test = pd.read_csv(ROOT / "data" / "processed" / "test.csv")
    inputs = [f["name"] for f in model.schema["features"]]
    records = test[inputs].to_dict("records")
    scores = pd.Series([r["failure_probability"] for r in predict_failure(records, model=model)])
    y = test[TARGET]
    result = {"model_version": model.version, "run_date": date.today().isoformat(), "test_rows": len(test),
              "failures": int(y.sum()), "pr_auc": round(float(average_precision_score(y, scores)), 4),
              "roc_auc": round(float(roc_auc_score(y, scores)), 4), "brier": round(float(brier_score_loss(y, scores)), 4),
              "thresholds": {}, "note": "Scores are rounded to 4 decimals, as the prediction engine returns them."}
    for objective, threshold in model.thresholds.items():
        alert = pd.Series([r["predicted_class"] for r in predict_failure(records, objective=objective, model=model)])
        result["thresholds"][objective] = {"threshold": threshold, **measure(y, alert)}
        if objective == model.default_objective and all(m in test for m in MODES):
            result["default_by_failure_mode"] = {
                m: {"rows": int(test[m].sum()), "caught": int(alert[test[m] == 1].sum())} for m in MODES}
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print(OUT.read_text())


if __name__ == "__main__":
    main()
