"""
explainability.py
-----------------
Which inputs pushed a prediction up or down (SHAP, as in Phase 5).

Kept separate from the prediction code on purpose: predictions never need SHAP, and `shap` is an optional
dependency (install it with `pip install shap`).

How to read the result: a contribution is how many points of the model SCORE the feature added (positive)
or removed (negative) for this machine-run, starting from the model's average score ("base_value"). It
describes how the MODEL uses its inputs; it does not show what causes a failure.
"""

import numpy as np

from .model_loader import load_model
from .preprocessing import ENGINEERED_DESCRIPTIONS
from .validation import validate_input

_EXPLAINERS = {}

NOTE = ("Contributions describe how the model uses its inputs (association learned from historical data), "
        "not what causes a failure. Related inputs share credit. Units: points of the model score (0-1).")


def _explainer(model):
    try:
        import shap
    except ImportError as error:                      # pragma: no cover - depends on the environment
        raise ImportError("Explanations need the optional 'shap' package: pip install shap") from error
    key = (model.version, model.sha256)
    if key not in _EXPLAINERS:
        _EXPLAINERS[key] = shap.TreeExplainer(model.pipeline[-1])
    return _EXPLAINERS[key]


def explain_prediction(input_data, top_n=5, model=None):
    """
    The `top_n` most influential features for each machine-run (single dict -> one dict; several -> list).

    Each entry of "top_features" contains: feature, value, contribution, direction, and `engineered_from`
    for features computed from the raw inputs (for example temp_diff).
    """
    if not isinstance(top_n, int) or top_n < 1:
        raise ValueError("top_n must be a positive integer.")
    model = model or load_model()
    validated = validate_input(input_data, model.schema)

    processed = model.pipeline[:-1].transform(validated.frame)          # the exact features the forest sees
    explainer = _explainer(model)
    raw = np.asarray(explainer.shap_values(processed, check_additivity=False))
    contributions = raw[:, :, 1] if raw.ndim == 3 else raw               # failure class
    base = float(np.atleast_1d(explainer.expected_value)[-1])
    scores = model.pipeline.predict_proba(validated.frame)[:, 1]

    results = []
    for i in range(len(processed)):
        row = dict(zip(processed.columns, contributions[i]))
        ranked = sorted(row, key=lambda f: abs(row[f]), reverse=True)
        top = []
        for feature in ranked[:top_n]:
            entry = {"feature": feature, "value": float(processed.iloc[i][feature]), "contribution": round(float(row[feature]), 4),
                     "direction": "raises the failure score" if row[feature] > 0 else "lowers the failure score"}
            if feature in ENGINEERED_DESCRIPTIONS:
                entry["engineered_from"] = ENGINEERED_DESCRIPTIONS[feature]
            top.append(entry)
        results.append({"failure_probability": round(float(scores[i]), 4), "base_value": round(base, 4),
                        "top_features": top,
                        "other_features_total": round(float(sum(row[f] for f in ranked[top_n:])), 4),
                        "model_version": model.version, "note": NOTE})
    return results[0] if validated.single else results
