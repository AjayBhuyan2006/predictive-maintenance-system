"""
build_model.py
--------------
Builds the production artifact (artifacts/production/) from the model selected in Phase 5.

Why a build step instead of "just retrain"?  Phases 3-5 deliberately never saved a fitted model. The model
selected in Phase 5 existed only as a recipe: the Random Forest settings in
artifacts/experiments/optimization/final_selection.json. This script fits that recipe ONCE on the training
split (data/processed/train.csv). There is no new hyper-parameter search, no new data and no use of the
held-out test set.

Rules enforced by this script:
  * A version directory (artifacts/production/versions/v<version>/) is NEVER overwritten.
  * Before the "current" files are replaced, the previous current version is preserved under versions/.
  * After writing, the artifact is reloaded (with checksum verification) and its predictions are compared
    with the in-memory model.

Usage (from the project root):
    python src/ml/build_model.py --version 1.0.0 --reason "Initial packaging of the Phase 5 selected model"
"""

import argparse
import json
import platform
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):                       # allows "python src/ml/build_model.py"
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import RepeatedStratifiedKFold

from ml.model_loader import (DEFAULT_MODEL_DIR, METADATA_FILENAME, MODEL_FILENAME, PROJECT_ROOT, REGISTRY_FILENAME,
                             clear_model_cache, load_model, sha256_of)
from ml.preprocessing import ENGINEERED_DESCRIPTIONS, RANDOM_STATE, RAW_FEATURES, SENSOR_COLUMNS, build_production_pipeline
from ml.validation import FEATURE_DEFINITIONS, REJECTED_COLUMNS

TARGET = "Machine failure"
SELECTION_JSON = PROJECT_ROOT / "artifacts" / "experiments" / "optimization" / "final_selection.json"
THRESHOLD_CSV = PROJECT_ROOT / "artifacts" / "experiments" / "optimization" / "threshold_selection.csv"
TRAIN_CSV = PROJECT_ROOT / "data" / "processed" / "train.csv"
LOW_MEDIUM_EDGE = 0.05          # documented in advance: the lowest band is "score below 0.05"


def _rel(path):
    """Project-relative path (metadata must never contain machine-specific absolute paths)."""
    try:
        return Path(path).resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return Path(path).name


def _binary_metrics(y, score, threshold):
    pred = (score >= threshold).astype(int)
    tp, fp = int(((pred == 1) & (y == 1)).sum()), int(((pred == 1) & (y == 0)).sum())
    fn, tn = int(((pred == 0) & (y == 1)).sum()), int(((pred == 0) & (y == 0)).sum())
    return {"roc_auc": round(float(roc_auc_score(y, score)), 4), "pr_auc": round(float(average_precision_score(y, score)), 4),
            "threshold": threshold, "recall": round(tp / (tp + fn), 4), "precision": round(tp / max(tp + fp, 1), 4),
            "false_alarm_rate": round(fp / (fp + tn), 4), "false_negatives": fn, "false_positives": fp, "rows": int(len(y))}


def _out_of_fold_scores(pipeline, X, y):
    """5-fold stratified out-of-fold scores (the same folds as Phases 3-5): every row is scored by a model that never saw it."""
    scores = np.zeros(len(y))
    folds = RepeatedStratifiedKFold(n_splits=5, n_repeats=1, random_state=RANDOM_STATE)
    for train_idx, val_idx in folds.split(X, y):
        model = clone(pipeline).fit(X.iloc[train_idx], y.iloc[train_idx])
        scores[val_idx] = model.predict_proba(X.iloc[val_idx])[:, 1]
    return scores


def _band_table(y, scores, edges):
    rows = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (scores >= lo) & ((scores < hi) if hi < 1.0 else (scores <= hi))
        n, f = int(mask.sum()), int(y[mask].sum())
        rows.append({"lower": lo, "upper": hi, "rows": n, "failures": f,
                     "observed_failure_rate": round(f / n, 4) if n else None,
                     "mean_score": round(float(scores[mask].mean()), 4) if n else None})
    return rows


def _feature_schema(X):
    features = []
    for spec in FEATURE_DEFINITIONS:
        spec = dict(spec)
        if spec["kind"] == "number":
            spec["training_min"], spec["training_max"] = float(X[spec["name"]].min()), float(X[spec["name"]].max())
        features.append(spec)
    gap = X["Process temperature [K]"] - X["Air temperature [K]"]
    return {"features": features, "feature_order": [f["name"] for f in features],
            "temp_gap_training_range": [float(gap.min()), float(gap.max())], "rejected_columns": dict(REJECTED_COLUMNS)}


def build(version, reason, train_csv=TRAIN_CSV, selection_json=SELECTION_JSON, output_dir=DEFAULT_MODEL_DIR):
    if not reason or len(reason.strip()) < 15:
        raise ValueError("A written justification (--reason, at least a short sentence) is required: models are not rebuilt without a reason.")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("version must look like 1.0.0 (major.minor.patch)")
    output_dir = Path(output_dir)
    version_dir = output_dir / "versions" / f"v{version}"
    if version_dir.exists():
        raise FileExistsError(f"Version {version} already exists at {version_dir}. Existing versions are never overwritten: choose a new version number.")

    selection = json.loads(Path(selection_json).read_text())
    if selection["selected_model"] != "Random Forest":
        raise ValueError(f"This builder packages the Random Forest selected in Phase 5, but the selection says {selection['selected_model']!r}.")
    params = selection["best_hyperparameters"]
    thresholds = selection["thresholds"]

    data = pd.read_csv(train_csv, index_col="source_row_index")
    X, y = data[RAW_FEATURES], data[TARGET]
    print(f"Training data: {len(y):,} rows, {int(y.sum())} failures ({y.mean() * 100:.2f} %)")

    pipeline = build_production_pipeline(params)
    print("Computing out-of-fold validation scores (5 folds) ...")
    oof = _out_of_fold_scores(pipeline, X, y)
    print("Fitting the final pipeline on all training rows ...")
    fitted = clone(pipeline).fit(X, y)
    fitted.set_params(model__n_jobs=1)       # trees are always built identically, but summing their votes in parallel can change the last decimal places
    train_scores = fitted.predict_proba(X)[:, 1]
    yv = y.to_numpy()

    a, b, c = thresholds["A"], thresholds["B"], thresholds["C"]
    edges = [0.0, LOW_MEDIUM_EDGE, a, b, 1.0]
    band_rows = _band_table(yv, oof, edges)
    descriptions = {
        "LOW": f"Score below {LOW_MEDIUM_EDGE}. The lowest-risk band.",
        "MEDIUM": f"Score from {LOW_MEDIUM_EDGE} up to the alert threshold {a}. Not an alert, but above the lowest band: worth watching.",
        "HIGH": f"Score from the alert threshold {a} (objective A) up to {b}. Raises a failure alert.",
        "CRITICAL": f"Score of {b} or more (the precision-first threshold, objective B). Raises a failure alert; in validation almost all such alerts were real failures.",
    }
    bands = []
    for name, row in zip(["LOW", "MEDIUM", "HIGH", "CRITICAL"], band_rows):
        rate = row["observed_failure_rate"]
        evidence = (f" Out-of-fold validation: {row['failures']} of {row['rows']} machine-runs in this band were real failures "
                    f"({rate * 100:.1f} %). These rates depend on this dataset's 3.4 % failure mix and are not guarantees." if rate is not None else "")
        bands.append({"name": name, "lower": row["lower"], "upper": row["upper"], "description": descriptions[name] + evidence,
                      "validation_rows": row["rows"], "validation_failures": row["failures"], "validation_failure_rate": rate})

    ths = pd.read_csv(THRESHOLD_CSV)
    ths = ths[ths["model"] == "Random Forest"].set_index("objective")
    objective_text = {"A": "Inspection-budget early warning: at most ~0.5 % of healthy runs raise a false alarm; catch as many failures as possible (default)",
                      "B": "Balanced: maximise F1", "C": "Alarm-trust first: precision of at least 0.95"}
    objectives = {}
    for key in "ABC":
        r = ths.loc[key]
        objectives[key] = {"threshold": thresholds[key], "objective": objective_text[key],
                           "validation_nested_cv": {"recall": round(float(r["recall"]), 4), "recall_95_ci": r["recall 95% CI"],
                                                    "precision": round(float(r["precision"]), 4), "precision_95_ci": r["precision 95% CI"],
                                                    "false_negatives_per_8000": int(r["FN"]), "false_positives_per_8000": int(r["FP"])}}

    schema = _feature_schema(X)
    created = datetime.now(timezone.utc).isoformat(timespec="seconds")
    metadata = {
        "model_name": "predictive-maintenance-failure-classifier",
        "model_version": version,
        "created_at_utc": created,
        "algorithm": "RandomForestClassifier (scikit-learn) inside a feature-engineering + encoding pipeline",
        "task": "Score between 0 and 1 for how much a machine-run resembles past failures (Machine failure = 1).",
        "hyperparameters": params,
        "random_state": RANDOM_STATE,
        "provenance": {
            "selection_file": _rel(selection_json), "selected_in": "Phase 5",
            "build_reason": reason.strip(),
            "training_note": "Fitted from the Phase 5 selected configuration. No new hyper-parameter search; the held-out test set is not used.",
        },
        "training_data": {"file": _rel(train_csv), "sha256": sha256_of(train_csv), "rows": int(len(y)), "failures": int(y.sum()),
                          "failure_rate": round(float(y.mean()), 4)},
        "feature_schema": schema,
        "engineered_features": ENGINEERED_DESCRIPTIONS,
        "model_input_columns_after_preprocessing": list(fitted[:-1].transform(X.head(2)).columns),
        "operating_thresholds": {"default_objective": selection["primary_operating_point"], "objectives": objectives,
                                 "note": "A prediction is a failure alert when the score is at or above the threshold of the chosen objective."},
        "risk_bands": bands,
        "calibration": {
            "calibrated": False,
            "note": ("The failure_probability is the Random Forest's score (the share of trees voting for failure). It ranks machine-runs well, "
                     "but it is NOT a calibrated real-world probability of failure: in this dataset only 3.4 % of machine-runs fail, and the "
                     "model was never calibrated. Use the table to see how scores related to observed failure rates in validation."),
            "method": "5-fold stratified out-of-fold scores of the production configuration on the 8,000 training rows",
            "table": _band_table(yv, oof, [0.0, 0.05, 0.10, a, 0.30, c, b, 0.70, 0.90, 1.0]),
        },
        "metrics": {
            "validation_nested_cv": {"source": "Phase 5 nested cross-validation on the training split (honest estimate: tuning never saw the held-out folds)",
                                     "held_out_pr_auc": round(selection["nested_validation"]["held_out_pr_auc"], 4),
                                     "held_out_roc_auc": round(selection["nested_validation"]["held_out_roc_auc"], 4),
                                     "untuned_baseline_pr_auc": round(selection["nested_validation"]["baseline_pr_auc"], 4)},
            "validation_out_of_fold_production_config": {**_binary_metrics(yv, oof, a),
                                                         "note": "5-fold out-of-fold scores of this exact configuration; slightly optimistic because the settings were chosen on these rows"},
            "training_set_resubstitution": {**_binary_metrics(yv, train_scores, a),
                                            "note": "OPTIMISTIC: the model was trained on these rows. Shown only to verify the build; never quote it as performance."},
        },
        "evaluation_status": {"held_out_test_set_evaluated_for_this_model": False,
                              "note": "Phase 4 evaluated the untuned baseline forest on the test set, not this tuned model. A confirmation on the held-out test set is still pending."},
        "limitations": [
            "Trained on the synthetic AI4I 2020 dataset: failures follow documented rules, so real machines will be less predictable.",
            "failure_probability is an uncalibrated model score, not a guaranteed real-world chance of failure.",
            "About 15 % of failures (random failures, tool-wear failures at a random moment, failures with no recorded cause) cannot be recognised from these sensors.",
            "Valid only for the six inputs and the machine types L, M and H; inputs outside the training range are extrapolations (a warning is returned).",
            "Outputs are decision-support signals, not guaranteed forecasts of machine failure.",
        ],
        "library_versions": {"python": platform.python_version(), "scikit-learn": sklearn.__version__, "numpy": np.__version__,
                             "pandas": pd.__version__, "joblib": joblib.__version__},
    }
    metadata = json.loads(json.dumps(metadata))        # plain JSON types only, identical to what is read back from disk

    oof_metrics = metadata["metrics"]["validation_out_of_fold_production_config"]
    if oof_metrics["false_alarm_rate"] > 0.005 * 1.25:
        print(f"\nWARNING: at the alert threshold {a} the out-of-fold false-alarm rate is {oof_metrics['false_alarm_rate'] * 100:.2f} %, above the "
              "0.5 % budget of objective A. The thresholds in the selection file do not fit this model: re-derive them (Phases 4-5) before using it.",
              file=sys.stderr)

    # ---- write the new version (never overwriting anything) ----
    version_dir.mkdir(parents=True)
    model_file = version_dir / MODEL_FILENAME
    joblib.dump({"pipeline": fitted, "metadata": metadata}, model_file)
    with_hash = {**metadata, "artifact": {"file": MODEL_FILENAME, "sha256": sha256_of(model_file), "size_bytes": model_file.stat().st_size}}
    (version_dir / METADATA_FILENAME).write_text(json.dumps(with_hash, indent=2))

    # ---- preserve the previous current version, then publish the new one as current ----
    registry_path = output_dir / REGISTRY_FILENAME
    registry = json.loads(registry_path.read_text()) if registry_path.exists() else {"current_version": None, "versions": []}
    current_meta = output_dir / METADATA_FILENAME
    if current_meta.exists():
        old_version = json.loads(current_meta.read_text())["model_version"]
        old_dir = output_dir / "versions" / f"v{old_version}"
        if not old_dir.exists():
            old_dir.mkdir(parents=True)
            shutil.copy2(output_dir / MODEL_FILENAME, old_dir / MODEL_FILENAME)
            shutil.copy2(current_meta, old_dir / METADATA_FILENAME)
        for entry in registry["versions"]:
            if entry["version"] == old_version:
                entry["status"] = "superseded"
    shutil.copy2(model_file, output_dir / MODEL_FILENAME)
    shutil.copy2(version_dir / METADATA_FILENAME, output_dir / METADATA_FILENAME)
    registry["versions"].append({"version": version, "created_at_utc": created, "artifact_sha256": with_hash["artifact"]["sha256"],
                                 "path": f"versions/v{version}", "status": "current", "scikit_learn": sklearn.__version__,
                                 "build_reason": reason.strip()})
    registry["current_version"] = version
    registry_path.write_text(json.dumps(registry, indent=2))

    # ---- verify what was written ----
    clear_model_cache()
    for loaded in (load_model(output_dir), load_model(output_dir, version=version)):
        reloaded = loaded.pipeline.predict_proba(X)[:, 1]
        worst = float(np.max(np.abs(reloaded - train_scores)))
        assert worst < 1e-12, f"Reloaded model does not reproduce the in-memory predictions (largest difference {worst:.2e})!"
    print(f"\nBuilt model version {version} -> {_rel(output_dir)}")
    print(f"  artifact sha256 : {with_hash['artifact']['sha256']}")
    print(f"  thresholds      : {thresholds} (default objective {selection['primary_operating_point']})")
    print(f"  validation (OOF): recall {metadata['metrics']['validation_out_of_fold_production_config']['recall']}, "
          f"precision {metadata['metrics']['validation_out_of_fold_production_config']['precision']}")
    print("  reloaded model reproduces the in-memory predictions: OK")
    return with_hash


def main():
    parser = argparse.ArgumentParser(description="Build the production model artifact (never overwrites an existing version).")
    parser.add_argument("--version", required=True, help="new version number, e.g. 1.0.0")
    parser.add_argument("--reason", required=True, help="why this build is justified (stored in the metadata)")
    parser.add_argument("--train-csv", default=str(TRAIN_CSV))
    parser.add_argument("--selection-json", default=str(SELECTION_JSON))
    parser.add_argument("--output-dir", default=str(DEFAULT_MODEL_DIR))
    args = parser.parse_args()
    build(args.version, args.reason, args.train_csv, args.selection_json, args.output_dir)


if __name__ == "__main__":
    main()
