"""
predictor.py
------------
The prediction interface. Every function validates its input, scores it with the loaded pipeline and
returns plain Python values (so results can be turned into JSON as they are).

Single machine-run in (a dict)  -> a single result out.
Several machine-runs in (a list of dicts or a DataFrame) -> a list of results.

IMPORTANT: the "failure_probability" is the Random Forest's score (the share of trees voting for
"failure"). It ranks machines well, but it is NOT a calibrated, real-world chance of failing. See
model_metadata.json -> "calibration" and the README of this package.
"""

from .model_loader import load_model
from .validation import validate_input


def risk_category(probability, risk_bands):
    """Map a score to the documented risk band: lower <= score < upper (the top band includes 1.0)."""
    for band in reversed(risk_bands):
        if probability >= band["lower"]:
            return band["name"]
    return risk_bands[0]["name"]


def _score(input_data, model, objective):
    model = model or load_model()
    objective = objective or model.default_objective
    if objective not in model.thresholds:
        raise ValueError(f"Unknown objective {objective!r}; available objectives: {sorted(model.thresholds)}")
    validated = validate_input(input_data, model.schema)
    scores = model.pipeline.predict_proba(validated.frame)[:, 1]
    return model, objective, validated, [float(s) for s in scores]


def _unwrap(results, single):
    return results[0] if single else results


def predict_failure(input_data, objective=None, model=None):
    """
    Full prediction for one or several machine-runs.

    Returns, per machine-run:
        predicted_class      1 = failure alert (score >= threshold), 0 = no alert
        predicted_label      "failure alert" or "no alert"
        failure_probability  the model's score between 0 and 1 (NOT a calibrated real-world probability)
        risk_category        LOW / MEDIUM / HIGH / CRITICAL (documented score bands)
        model_version        version of the model that produced the result
        objective, alert_threshold   the maintenance objective ("A", "B" or "C") and its threshold
        warnings             e.g. inputs outside the range seen in training
    """
    model, objective, validated, scores = _score(input_data, model, objective)
    threshold = model.thresholds[objective]
    results = []
    for score, warns in zip(scores, validated.warnings):
        alert = int(score >= threshold)
        results.append({
            "predicted_class": alert,
            "predicted_label": "failure alert" if alert else "no alert",
            "failure_probability": round(score, 4),
            "risk_category": risk_category(score, model.risk_bands),
            "model_version": model.version,
            "objective": objective,
            "alert_threshold": threshold,
            "warnings": warns,
        })
    return _unwrap(results, validated.single)


def predict_failure_probability(input_data, model=None):
    """Only the score: a float for one machine-run, a list of floats for several."""
    _, _, validated, scores = _score(input_data, model, None)
    scores = [round(s, 4) for s in scores]
    return scores[0] if validated.single else scores


def classify_machine_risk(input_data, model=None):
    """Risk category with its documented definition (and the score it is based on)."""
    model, _, validated, scores = _score(input_data, model, None)
    descriptions = {b["name"]: b["description"] for b in model.risk_bands}
    results = []
    for score, warns in zip(scores, validated.warnings):
        category = risk_category(score, model.risk_bands)
        results.append({"risk_category": category, "risk_description": descriptions[category],
                        "failure_probability": round(score, 4), "model_version": model.version, "warnings": warns})
    return _unwrap(results, validated.single)
