"""
final_test.py
-------------
The ONLY place in the evaluation code that reads the held-out test split.
It must be called once, after the model and thresholds have been frozen.
"""

import pandas as pd

from preprocessing.config import ORIGINAL_FEATURE_COLS, PROCESSED_DIR, TARGET_COL


def load_test_split(processed_dir=PROCESSED_DIR):
    """Read the held-out test split written by Phase 2."""
    test = pd.read_csv(processed_dir / "test.csv", index_col="source_row_index")
    return test[ORIGINAL_FEATURE_COLS], test[TARGET_COL]
