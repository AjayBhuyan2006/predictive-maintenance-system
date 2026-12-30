"""
pipeline.py
-----------
Builds the preprocessing steps: feature engineering -> encoding -> scaling,
and (optionally) joins them with a resampler and a model into ONE pipeline.

IMPORTANT: these objects only DESCRIBE the steps. Nothing is learned until
`.fit()` is called, and we only ever call `.fit()` on TRAINING data. Calling
`.transform()` on test data then re-uses the training statistics.
"""

from imblearn.pipeline import Pipeline as ImbPipeline
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .config import ENGINEERED_FEATURES, SENSOR_COLS, TYPE_CATEGORIES
from .features import FeatureEngineer


def _make_steps(engineered_features, scale):
    """Return the list of (name, transformer) preprocessing steps."""
    engineered_features = tuple(engineered_features)

    binary_features = [f for f in engineered_features if f == "wear_over_200"]
    continuous = SENSOR_COLS + [f for f in engineered_features
                                if f not in binary_features]

    columns = ColumnTransformer(
        transformers=[
            ("continuous", StandardScaler() if scale else "passthrough", continuous),
            ("binary", "passthrough", binary_features),
            ("type", OneHotEncoder(categories=[TYPE_CATEGORIES],
                                   handle_unknown="ignore", sparse_output=False),
             ["Type"]),
        ],
        verbose_feature_names_out=False,
    )
    columns.set_output(transform="pandas")     # keep column names for readability

    return [("engineer", FeatureEngineer(features=engineered_features)),
            ("columns", columns)]


def build_preprocessor(engineered_features=tuple(ENGINEERED_FEATURES), scale=True):
    """
    Preprocessing only (no model).

    engineered_features : engineered features to add ( () = original features only ).
    scale : True  -> StandardScaler on continuous columns
                     (linear models, SMOTE, distance-based models)
            False -> leave numbers unscaled (tree-based models)
    """
    return Pipeline(_make_steps(engineered_features, scale))


def build_model_pipeline(model, sampler=None,
                         engineered_features=tuple(ENGINEERED_FEATURES), scale=True):
    """
    Preprocessing -> (optional resampler) -> model, as ONE pipeline.

    Because everything is inside one object, cross-validation re-fits every
    step on the training part of each fold only, and the resampler is applied
    ONLY while fitting (never when predicting on validation/test data).
    """
    steps = _make_steps(engineered_features, scale)
    if sampler is not None:
        steps.append(("sampler", sampler))
    steps.append(("model", model))
    return ImbPipeline(steps)
