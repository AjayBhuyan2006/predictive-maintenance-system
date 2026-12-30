"""
splitting.py
------------
Stratified train/test split. The test set is created ONCE, written to disk,
and then left alone until the final evaluation in a later phase.
"""

from sklearn.model_selection import train_test_split

from .config import RANDOM_STATE, TARGET_COL, TEST_SIZE


def make_train_test_split(cleaned_df, test_size=TEST_SIZE, random_state=RANDOM_STATE):
    """Return X_train, X_test, y_train, y_test, stratified on the target."""
    X = cleaned_df.drop(columns=[TARGET_COL])
    y = cleaned_df[TARGET_COL]
    return train_test_split(X, y, test_size=test_size,
                           stratify=y, random_state=random_state)
