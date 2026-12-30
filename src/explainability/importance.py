"""
importance.py
-------------
Feature-importance tools.

Three families, which answer DIFFERENT questions:
  * built-in importance  - how much did the model USE each feature while it was being trained?
        (Random Forest: impurity decrease; XGBoost: split gain; Logistic Regression: coefficient size)
  * permutation importance - how much WORSE does the model score on UNSEEN data when this feature's values are shuffled?
  * SHAP (see shap_tools.py) - how much does each feature push each individual prediction up or down?
"""

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance


def processed_feature_names(pipeline, X):
    """Names of the 12 columns the model really sees (after feature engineering / encoding / scaling)."""
    return list(pipeline[:-1].transform(X.head(5)).columns)


def processed_matrix(pipeline, X):
    return pipeline[:-1].transform(X)


def final_estimator(pipeline):
    return pipeline[-1]


def builtin_importance(pipeline, names, model_name):
    """Built-in importance of the fitted model, normalised to sum to 1 (signed coefficients for LR)."""
    est = final_estimator(pipeline)
    if model_name == "Random Forest":
        values = est.feature_importances_
    elif model_name == "XGBoost":
        values = est.named_steps["xgb"].feature_importances_      # 'gain'
    elif model_name == "Logistic Regression":
        values = est.coef_.ravel()                                  # on standardised features
    else:
        raise ValueError(model_name)
    return pd.Series(values, index=names, name="builtin")


def permutation_processed(pipeline, X_val, y_val, n_repeats=10, seed=42):
    """
    Permutation importance on the 12 model-input columns, measured as the drop in PR-AUC on held-out rows.
    """
    Xp = processed_matrix(pipeline, X_val)
    result = permutation_importance(final_estimator(pipeline), Xp, y_val, scoring="average_precision",
                                    n_repeats=n_repeats, random_state=seed, n_jobs=1)
    return pd.DataFrame({"mean": result.importances_mean, "std": result.importances_std}, index=Xp.columns)


def permutation_raw(pipeline, X_val, y_val, n_repeats=10, seed=42):
    """
    Permutation importance on the 6 RAW input columns (Type + 5 sensors), pushing the shuffled values through
    the entire pipeline (so engineered features such as power are recomputed from the shuffled sensors).
    """
    result = permutation_importance(pipeline, X_val, y_val, scoring="average_precision",
                                    n_repeats=n_repeats, random_state=seed, n_jobs=1)
    return pd.DataFrame({"mean": result.importances_mean, "std": result.importances_std}, index=X_val.columns)
