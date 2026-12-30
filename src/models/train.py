"""
train.py
--------
Model definitions and leak-free cross-validation for Phase 3.

Design rules
  * Every model lives inside ONE pipeline: preprocessing -> (optional
    resampler) -> model. Cross-validation therefore re-fits every step on the
    training part of each fold only.
  * Only the TRAINING data is ever loaded here. The test set is not used.
  * Hyper-parameters are sensible BASELINES, deliberately not tuned.
"""

import time

import numpy as np
import pandas as pd
from imblearn.over_sampling import RandomOverSampler
from sklearn.base import clone
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from preprocessing import build_model_pipeline
from preprocessing.config import (ORIGINAL_FEATURE_COLS, PROCESSED_DIR,
                                  RANDOM_STATE, TARGET_COL)

# Imbalance-handling options understood by build_pipeline()
IMBALANCE_OPTIONS = ("none", "class_weight", "oversample")

METRIC_COLUMNS = ["accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc"]


# ---------------------------------------------------------------- data
def load_training_data(processed_dir=PROCESSED_DIR):
    """Load ONLY the Phase 2 training split (train.csv). The held-out split is never read here."""
    train = pd.read_csv(processed_dir / "train.csv", index_col="source_row_index")
    X_train = train[ORIGINAL_FEATURE_COLS]
    y_train = train[TARGET_COL]
    return X_train, y_train


# ---------------------------------------------------------------- models
def _to_numpy(X):
    # XGBoost rejects column names containing '[' or ']' (e.g. 'Torque [Nm]'),
    # so XGBoost receives a plain array. Column ORDER is unchanged.
    return np.asarray(X, dtype="float64")


def _make_estimator(name, imbalance, random_state, pos_weight):
    """Return a fresh, untrained estimator for the given model name."""
    weighted = imbalance == "class_weight"

    if name == "Baseline: always 'no failure'":
        return DummyClassifier(strategy="most_frequent")
    if name == "Baseline: random (class ratio)":
        return DummyClassifier(strategy="stratified", random_state=random_state)

    if name == "Logistic Regression":
        return LogisticRegression(max_iter=5000, random_state=random_state,
                                  class_weight="balanced" if weighted else None)

    if name == "Decision Tree":
        return DecisionTreeClassifier(max_depth=6, min_samples_leaf=5,
                                      random_state=random_state,
                                      class_weight="balanced" if weighted else None)

    if name == "Random Forest":
        return RandomForestClassifier(n_estimators=300, min_samples_leaf=2,
                                      random_state=random_state, n_jobs=-1,
                                      class_weight="balanced_subsample" if weighted else None)

    if name == "XGBoost":
        xgb = XGBClassifier(n_estimators=300, max_depth=4, learning_rate=0.1,
                            subsample=0.8, colsample_bytree=0.8,
                            eval_metric="logloss", random_state=random_state,
                            n_jobs=1, verbosity=0,
                            scale_pos_weight=pos_weight if weighted else 1.0)
        return Pipeline([("to_numpy", FunctionTransformer(_to_numpy)), ("xgb", xgb)])

    raise ValueError(f"Unknown model name: {name}")


# Which models need scaled inputs (linear / distance-based) and which do not.
NEEDS_SCALING = {"Logistic Regression": True}

BASELINE_NAMES = ["Baseline: always 'no failure'", "Baseline: random (class ratio)"]
MODEL_NAMES = ["Logistic Regression", "Decision Tree", "Random Forest", "XGBoost"]


def build_pipeline(name, imbalance="class_weight", y_train=None, random_state=RANDOM_STATE):
    """
    Build the complete pipeline for one model.

    imbalance : 'none'         - train on the natural class distribution
                'class_weight' - penalise mistakes on failures more heavily
                'oversample'   - random oversampling, applied INSIDE the pipeline
                                 (only while fitting, never when predicting)
    y_train   : used only to count classes for XGBoost's scale_pos_weight.
                Because folds are stratified, this ratio is the same inside every
                fold, and it is a class COUNT, not information about any feature.
    """
    if imbalance not in IMBALANCE_OPTIONS:
        raise ValueError(f"imbalance must be one of {IMBALANCE_OPTIONS}")

    pos_weight = 1.0
    if y_train is not None:
        pos_weight = float((y_train == 0).sum() / (y_train == 1).sum())

    estimator = _make_estimator(name, imbalance, random_state, pos_weight)
    sampler = RandomOverSampler(random_state=random_state) if imbalance == "oversample" else None

    return build_model_pipeline(estimator, sampler=sampler,
                                scale=NEEDS_SCALING.get(name, False))


# ---------------------------------------------------------------- evaluation
def _scores(y_true, y_pred, y_proba):
    """The six metrics for one set of predictions (failure = positive class)."""
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(y_true, y_pred, zero_division=0),
        "recall": recall_score(y_true, y_pred, zero_division=0),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "roc_auc": roc_auc_score(y_true, y_proba),
        "pr_auc": average_precision_score(y_true, y_proba),
        
    }


def evaluate_model_cv(pipeline, X, y, cv, oof_folds=None):
    """
    Stratified cross-validation of one pipeline, done explicitly so every step
    is visible.

    Returns
    -------
    fold_scores : DataFrame, one row per fold (validation metrics, training
                  PR-AUC / recall for the over-fitting check, and fit time).
    oof_proba   : array, the predicted failure probability of every training
                  row, produced by the fold in which that row was NOT trained on
                  ('out-of-fold' predictions).

    oof_folds : with repeated CV, how many folds make up ONE full pass over the
                data (e.g. 5). Out-of-fold predictions are then kept from the
                first pass only, so each row has exactly one. Default: all folds.
    """
    if oof_folds is None:
        oof_folds = cv.get_n_splits()
    oof_proba = np.zeros(len(y))
    oof_pred = np.zeros(len(y), dtype=int)
    rows = []

    for fold, (train_idx, val_idx) in enumerate(cv.split(X, y), start=1):
        X_tr, X_val = X.iloc[train_idx], X.iloc[val_idx]
        y_tr, y_val = y.iloc[train_idx], y.iloc[val_idx]

        model = clone(pipeline)                       # a fresh, unfitted copy for each fold

        start = time.perf_counter()
        model.fit(X_tr, y_tr)                         # everything is fitted on the training part only
        fit_time = time.perf_counter() - start

        val_proba = model.predict_proba(X_val)[:, 1]
        val_pred = model.predict(X_val)
        train_proba = model.predict_proba(X_tr)[:, 1]
        train_pred = model.predict(X_tr)

        row = {"fold": fold, "repeat": (fold - 1) // oof_folds + 1,
               **_scores(y_val, val_pred, val_proba), "fit_time_s": fit_time}
        train_scores = _scores(y_tr, train_pred, train_proba)
        row["train_pr_auc"] = train_scores["pr_auc"]
        row["train_recall"] = train_scores["recall"]
        rows.append(row)

        if fold <= oof_folds:                         # first pass over the data only
            oof_proba[val_idx] = val_proba
            oof_pred[val_idx] = val_pred

    return pd.DataFrame(rows), oof_proba, oof_pred
