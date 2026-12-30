"""
oof.py
------
Out-of-fold (OOF) scores: every training row is scored by a model that did NOT
see that row. Repeating the stratified 5-fold CV three times gives three
independent OOF scores per row, which makes threshold decisions much steadier
than a single pass.

The folds are identical to those used in Phase 3 (same seed, same splitter).
"""

import numpy as np
from sklearn.base import clone
from sklearn.model_selection import RepeatedStratifiedKFold

from preprocessing.config import RANDOM_STATE


def collect_oof_scores(pipeline, X, y, n_splits=5, n_repeats=3, random_state=RANDOM_STATE):
    """Return an array of shape (n_repeats, n_rows): P(failure) for every row, per repeat."""
    cv = RepeatedStratifiedKFold(n_splits=n_splits, n_repeats=n_repeats, random_state=random_state)
    scores = np.zeros((n_repeats, len(y)))

    for fold, (train_idx, val_idx) in enumerate(cv.split(X, y)):
        repeat = fold // n_splits
        model = clone(pipeline)                                  # fresh, unfitted copy
        model.fit(X.iloc[train_idx], y.iloc[train_idx])          # fitted on the training part only
        scores[repeat, val_idx] = model.predict_proba(X.iloc[val_idx])[:, 1]

    return scores
