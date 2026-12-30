"""
search_spaces.py
----------------
Pipelines and (deliberately small, meaningful) search spaces for tuning.

Every pipeline is  feature engineering -> encoding/scaling -> model , so during
cross-validation the preprocessing is re-fitted on each training part only.
"""

import inspect

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer
from xgboost import XGBClassifier

from models.train import _to_numpy
from preprocessing import build_model_pipeline
from preprocessing.config import RANDOM_STATE

MODEL_NAMES = ["Random Forest", "XGBoost", "Logistic Regression"]

# Random-search budget (number of settings tried per search)
N_ITER = {"Random Forest": 20, "XGBoost": 30}


def _check_logistic_api():
    """
    `penalty` was deprecated in scikit-learn 1.8 and removed in 1.10; L1/L2 are now chosen with
    `l1_ratio` (0 = L2, 1 = L1). On older versions `l1_ratio` would be silently ignored, so we refuse to run.
    """
    default = inspect.signature(LogisticRegression).parameters["penalty"].default if "penalty" in \
        inspect.signature(LogisticRegression).parameters else None
    if "penalty" in inspect.signature(LogisticRegression).parameters and default != "deprecated":
        raise RuntimeError("This code needs scikit-learn >= 1.8 (penalty is chosen via l1_ratio).")


def search_space(name, class_ratio):
    """Return (parameter space keyed by the final-estimator parameter names, uses_grid)."""
    if name == "Random Forest":
        return {
            "n_estimators": [200, 300, 400, 600],
            "max_depth": [None, 6, 10, 14],
            "min_samples_split": [2, 5, 10, 20],
            "min_samples_leaf": [1, 2, 4, 8],
            "max_features": ["sqrt", 0.5, 0.75, 1.0],
            "class_weight": [None, "balanced_subsample"],
        }, False
    if name == "XGBoost":
        return {
            "n_estimators": [100, 200, 300, 500],
            "max_depth": [2, 3, 4, 5, 6],
            "learning_rate": [0.03, 0.05, 0.1, 0.2],
            "subsample": [0.6, 0.8, 1.0],
            "colsample_bytree": [0.6, 0.8, 1.0],
            "min_child_weight": [1, 3, 5, 10],
            # none / moderate / full re-weighting of failures (a class COUNT ratio, not feature information)
            "scale_pos_weight": [1.0, round(float(np.sqrt(class_ratio)), 2), round(float(class_ratio), 2)],
        }, False
    if name == "Logistic Regression":
        return {
            "C": [0.01, 0.1, 1, 10, 100],
            "l1_ratio": [0.0, 1.0],              # 0.0 = L2 penalty, 1.0 = L1 penalty
            "class_weight": [None, "balanced"],
        }, True
    raise ValueError(name)


def base_estimator(name):
    if name == "Random Forest":
        return RandomForestClassifier(random_state=RANDOM_STATE, n_jobs=-1)
    if name == "XGBoost":
        xgb = XGBClassifier(eval_metric="logloss", random_state=RANDOM_STATE, n_jobs=1, verbosity=0)
        # XGBoost rejects column names containing '[' or ']' -> hand it a plain array (same column order)
        return Pipeline([("to_numpy", FunctionTransformer(_to_numpy)), ("xgb", xgb)])
    if name == "Logistic Regression":
        _check_logistic_api()
        return LogisticRegression(solver="saga", max_iter=5000, random_state=RANDOM_STATE)
    raise ValueError(name)


def prefixed(name, params):
    """Parameter names as seen from the full pipeline."""
    prefix = "model__xgb__" if name == "XGBoost" else "model__"
    return {prefix + k: v for k, v in params.items()}


def unprefixed(name, params):
    prefix = "model__xgb__" if name == "XGBoost" else "model__"
    return {k[len(prefix):]: v for k, v in params.items()}


def build_search_pipeline(name, class_ratio=None, params=None):
    """Full pipeline for `name`, optionally with fixed hyper-parameters (final model)."""
    pipeline = build_model_pipeline(base_estimator(name), sampler=None, scale=(name == "Logistic Regression"))
    if params:
        pipeline.set_params(**prefixed(name, params))
    return pipeline
