"""
features.py
-----------
Domain-inspired feature engineering, packaged as a scikit-learn transformer
so it can live INSIDE a Pipeline (and be applied identically to training data,
test data and, later, new data arriving at the backend).

Every feature uses ONLY the sensor columns of the same row. Nothing here looks
at the target or at other rows, so it cannot leak information about the label.
"""

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin

from .config import ENGINEERED_FEATURES, WEAR_THRESHOLD_MIN


class FeatureEngineer(BaseEstimator, TransformerMixin):
    """
    Adds a chosen subset of engineered features to a DataFrame.

    Parameters
    ----------
    features : sequence of str
        Which features to add; any subset of ENGINEERED_FEATURES. An empty
        sequence returns the data unchanged (the 'original feature set').
    wear_threshold : float
        Tool-wear level (minutes) used by 'wear_over_200'.

    Features
    --------
    temp_diff     = process temperature - air temperature      [K]
        Heat that must be carried away. A small gap means poor heat flow
        (heat-dissipation failures).
    power_w       = torque * angular speed = torque * rpm * 2*pi/60   [W]
        Mechanical power. Torque and speed are strongly inversely related
        (-0.88), so each alone is ambiguous; power combines them and fails at
        BOTH extremes (too low / too high).
    strain        = tool wear * torque                          [min*Nm]
        A worn tool under heavy torque is under the most mechanical strain
        (overstrain failures).
    wear_over_200 = 1 if tool wear >= wear_threshold else 0
        Phase 1 showed failure rate jumping from ~2-3 % to ~15 % beyond
        ~200 min of tool wear: a threshold effect, which a linear model cannot
        express from the raw column.
    """

    def __init__(self, features=tuple(ENGINEERED_FEATURES),
                 wear_threshold=WEAR_THRESHOLD_MIN):
        self.features = features
        self.wear_threshold = wear_threshold

    def fit(self, X, y=None):
        # Stateless: nothing is learned from the data (so nothing can leak).
        unknown = set(self.features) - set(ENGINEERED_FEATURES)
        if unknown:
            raise ValueError(f"Unknown engineered features: {sorted(unknown)}")
        self.feature_names_in_ = np.array(X.columns, dtype=object)
        return self

    def get_feature_names_out(self, input_features=None):
        # New columns are always appended in the order of ENGINEERED_FEATURES.
        added = [f for f in ENGINEERED_FEATURES if f in self.features]
        return np.array(list(self.feature_names_in_) + added, dtype=object)

    def transform(self, X):
        X = X.copy()
        air = X["Air temperature [K]"]
        proc = X["Process temperature [K]"]
        rpm = X["Rotational speed [rpm]"]
        torque = X["Torque [Nm]"]
        wear = X["Tool wear [min]"]

        if "temp_diff" in self.features:
            X["temp_diff"] = proc - air
        if "power_w" in self.features:
            X["power_w"] = torque * rpm * 2 * np.pi / 60
        if "strain" in self.features:
            X["strain"] = wear * torque
        if "wear_over_200" in self.features:
            X["wear_over_200"] = (wear >= self.wear_threshold).astype("float64")
        return X
