"""
shap_tools.py
-------------
SHAP (SHapley Additive exPlanations) helpers for the tree models.

SHAP splits a prediction into one contribution per feature:
    model output for one machine-run = base value + sum of its feature contributions
A POSITIVE contribution pushes that prediction toward 'failure', a NEGATIVE one pushes it toward 'no failure'.
SHAP describes how the MODEL uses its inputs. It does not show that changing a feature would change reality.
"""

import numpy as np
import pandas as pd
import shap


def tree_shap(pipeline, X_proc, model_name):
    """
    SHAP values for the failure class of a fitted tree model.

    Returns (values, base_value, unit):
        values     DataFrame (rows x features)
        base_value the model's average output
        unit       'probability' (Random Forest) or 'log-odds' (XGBoost)
    """
    est = pipeline[-1]
    if model_name == "Random Forest":
        explainer = shap.TreeExplainer(est)
        raw = explainer.shap_values(X_proc, check_additivity=False)
        unit = "probability"
        base = explainer.expected_value
    elif model_name == "XGBoost":
        booster_model = est.named_steps["xgb"]
        explainer = shap.TreeExplainer(booster_model)
        raw = explainer.shap_values(X_proc.values)
        unit = "log-odds"
        base = explainer.expected_value
    else:
        raise ValueError(f"SHAP tree explainer is not used for {model_name}")

    raw = np.asarray(raw)
    if raw.ndim == 3:                       # (rows, features, classes) in newer shap  -> failure class
        raw = raw[:, :, 1]
        base = np.atleast_1d(base)[1]
    elif isinstance(raw, list):
        raw = np.asarray(raw[1])
    base = float(np.atleast_1d(base)[-1]) if np.ndim(base) else float(base)
    return pd.DataFrame(raw, columns=X_proc.columns, index=X_proc.index), base, unit
