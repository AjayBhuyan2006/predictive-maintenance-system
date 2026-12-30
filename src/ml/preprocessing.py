"""
preprocessing.py
----------------
Feature engineering and the complete (unfitted) production pipeline.

This is a self-contained copy of the logic developed in Phase 2 (src/preprocessing), so that the prediction
engine does not depend on notebook-era code. A test (tests/ml/test_reproducibility.py) checks that it
produces exactly the same features as the Phase 2 code.

The pipeline is  feature engineering -> encoding -> Random Forest.
All learned values (the forest) are fixed when the artifact is built. At prediction time nothing is
re-fitted: the loaded pipeline only transforms and scores.
"""

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

RANDOM_STATE = 42
TYPE_CATEGORIES = ["L", "M", "H"]
SENSOR_COLUMNS = ["Air temperature [K]", "Process temperature [K]", "Rotational speed [rpm]",
                  "Torque [Nm]", "Tool wear [min]"]
RAW_FEATURES = ["Type"] + SENSOR_COLUMNS                       # the six inputs a caller must provide
ENGINEERED_FEATURES = ["temp_diff", "power_w", "strain", "wear_over_200"]
WEAR_THRESHOLD_MIN = 200

ENGINEERED_DESCRIPTIONS = {
    "temp_diff": "Process temperature - Air temperature [K]",
    "power_w": "Torque [Nm] * Rotational speed [rpm] * 2*pi/60 [W]",
    "strain": "Tool wear [min] * Torque [Nm]",
    "wear_over_200": "1 if Tool wear >= 200 min, else 0",
}


class FeatureEngineer(BaseEstimator, TransformerMixin):
    """Adds the four engineered features. Stateless: it learns nothing from data."""

    def __init__(self, wear_threshold=WEAR_THRESHOLD_MIN):
        self.wear_threshold = wear_threshold

    def fit(self, X, y=None):
        self.feature_names_in_ = np.array(X.columns, dtype=object)
        return self

    def get_feature_names_out(self, input_features=None):
        return np.array(list(self.feature_names_in_) + ENGINEERED_FEATURES, dtype=object)

    def transform(self, X):
        X = X.copy()
        torque, rpm, wear = X["Torque [Nm]"], X["Rotational speed [rpm]"], X["Tool wear [min]"]
        X["temp_diff"] = X["Process temperature [K]"] - X["Air temperature [K]"]
        X["power_w"] = torque * rpm * 2 * np.pi / 60
        X["strain"] = wear * torque
        X["wear_over_200"] = (wear >= self.wear_threshold).astype("float64")
        return X


def build_production_pipeline(hyperparameters):
    """
    The complete unfitted pipeline for the selected model (Random Forest).

    `hyperparameters` are the Phase 5 settings (n_estimators, max_depth, ...). The Random Forest does not
    need feature scaling, so the continuous columns are passed through unchanged (as in Phase 5).
    Unknown machine types raise an error instead of being silently encoded as zeros.
    """
    columns = ColumnTransformer(
        transformers=[
            ("continuous", "passthrough", SENSOR_COLUMNS + ["temp_diff", "power_w", "strain"]),
            ("binary", "passthrough", ["wear_over_200"]),
            ("type", OneHotEncoder(categories=[TYPE_CATEGORIES], handle_unknown="error", sparse_output=False), ["Type"]),
        ],
        verbose_feature_names_out=False,
    )
    columns.set_output(transform="pandas")
    forest = RandomForestClassifier(random_state=RANDOM_STATE, n_jobs=-1, **hyperparameters)
    return Pipeline([("engineer", FeatureEngineer()), ("columns", columns), ("model", forest)])
