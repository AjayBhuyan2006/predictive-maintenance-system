"""
cleaning.py
-----------
Data validation and cleaning for the AI4I 2020 dataset.

Philosophy: INSPECT FIRST, CHANGE ONLY WITH A REASON. These functions report
problems loudly; they never silently delete rows.
"""

import pandas as pd

from .config import (CATEGORICAL_COLS, EXCLUDED_COLS, FAILURE_MODE_COLS,
                     ORIGINAL_FEATURE_COLS, SENSOR_COLS, TARGET_COL,
                     TYPE_CATEGORIES)


def validate_raw_data(df):
    """Run every validity check and return a {description: passed} dictionary."""
    return {
        "No missing values":
            int(df.isnull().sum().sum()) == 0,
        "No fully duplicated rows":
            int(df.duplicated().sum()) == 0,
        "Type contains only L / M / H":
            set(df["Type"].unique()) <= set(TYPE_CATEGORIES),
        "Air temperature in a plausible range (250-350 K)":
            df["Air temperature [K]"].between(250, 350).all(),
        "Process temperature in a plausible range (250-400 K)":
            df["Process temperature [K]"].between(250, 400).all(),
        "Process temperature > air temperature":
            (df["Process temperature [K]"] > df["Air temperature [K]"]).all(),
        "Rotational speed > 0":
            (df["Rotational speed [rpm]"] > 0).all(),
        "Torque > 0":
            (df["Torque [Nm]"] > 0).all(),
        "Tool wear >= 0":
            (df["Tool wear [min]"] >= 0).all(),
        "Target contains only 0 / 1":
            df[TARGET_COL].isin([0, 1]).all(),
    }


def clean_data(df):
    """
    Return a cleaned copy containing ONLY the model inputs and the target.

    What this function does (and does not do):
      * keeps every row  (nothing is removed - see the notebook for why),
      * removes identifier and failure-mode columns (not allowed as inputs),
      * enforces consistent data types,
      * tidies the text in 'Type' (strip spaces, upper-case).
    """
    cleaned = df.copy()

    # Safety: stop immediately if any hard validity rule is broken.
    failed = [rule for rule, ok in validate_raw_data(cleaned).items() if not ok]
    if failed:
        raise ValueError(f"Data validation failed for: {failed}")

    cleaned["Type"] = cleaned["Type"].astype(str).str.strip().str.upper()
    cleaned[SENSOR_COLS] = cleaned[SENSOR_COLS].astype("float64")
    cleaned[TARGET_COL] = cleaned[TARGET_COL].astype("int64")

    cleaned = cleaned.drop(columns=EXCLUDED_COLS)
    return cleaned[ORIGINAL_FEATURE_COLS + [TARGET_COL]]
