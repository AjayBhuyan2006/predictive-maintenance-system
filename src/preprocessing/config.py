"""
config.py
---------
Single place for column names and project-wide settings, so that the notebook,
the preprocessing code and (later) the training and backend code never disagree.
"""

from pathlib import Path

# ---- Folders ----
PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_PATH = PROJECT_ROOT / "data" / "raw" / "ai4i2020.csv"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

# ---- Reproducibility / split settings ----
RANDOM_STATE = 42
TEST_SIZE = 0.20

# ---- Column roles ----
TARGET_COL = "Machine failure"

# Identifiers: describe WHICH row, not HOW the machine behaves.
IDENTIFIER_COLS = ["UDI", "Product ID"]

# Failure modes: part of the definition of the target -> target leakage.
FAILURE_MODE_COLS = ["TWF", "HDF", "PWF", "OSF", "RNF"]

# Columns that must never be model inputs.
EXCLUDED_COLS = IDENTIFIER_COLS + FAILURE_MODE_COLS

# Legitimate model inputs (before feature engineering).
CATEGORICAL_COLS = ["Type"]
TYPE_CATEGORIES = ["L", "M", "H"]          # Low, Medium, High quality
SENSOR_COLS = [
    "Air temperature [K]",
    "Process temperature [K]",
    "Rotational speed [rpm]",
    "Torque [Nm]",
    "Tool wear [min]",
]
ORIGINAL_FEATURE_COLS = CATEGORICAL_COLS + SENSOR_COLS

# Engineered features (see features.py for the reasoning behind each).
ENGINEERED_FEATURES = ["temp_diff", "power_w", "strain", "wear_over_200"]
WEAR_THRESHOLD_MIN = 200
