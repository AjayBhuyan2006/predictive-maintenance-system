# ML evaluation summary

## Model

Version 1.0.1: engineered features and one-hot type, then `RandomForestClassifier(n_estimators=400, max_depth=6,
min_samples_leaf=2, max_features=1.0, random_state=42)`. No resampling or class weights; imbalance is handled by
the alert threshold. The loader checks the file hash, scikit-learn version and embedded metadata.

## Three sets of figures, not to be mixed

| Estimate | Model | PR-AUC | ROC-AUC |
|---|---|---|---|
| Nested CV on training data (tuning never saw the held-out folds) | tuned | 0.914 | 0.972 |
| Held-out test set (Phase 4) | untuned 300-tree forest | 0.894 | 0.972 |
| Held-out test set (Phase 12) | **tuned, packaged** | **0.905** | **0.978** |

Phase 12 confirmation (`artifacts/evaluation/tuned_model_test_results.json`): 2,000 rows, 68 failures, Brier 0.0065.

| Threshold | TP | FN | FP | TN | Recall | Precision | F1 |
|---|---|---|---|---|---|---|---|
| A 0.215 | 57 | 11 | 4 | 1928 | 0.838 | 0.934 | 0.884 |
| B 0.535 | 52 | 16 | 0 | 1932 | 0.765 | 1.000 | 0.867 |
| C 0.395 | 56 | 12 | 3 | 1929 | 0.824 | 0.949 | 0.882 |

The test results are close to the cross-validation estimate (recall 0.852, precision 0.909 at threshold A).

## By failure mode (threshold A, test set)

| Mode | Failures in test set | Caught |
|---|---|---|
| Heat dissipation (HDF) | 29 | 29 |
| Power (PWF) | 13 | 13 |
| Overstrain (OSF) | 16 | 16 |
| Tool wear (TWF) | 10 | 1 |
| of which tool wear only | 9 | **0** |

A row can have more than one mode. Tool-wear failures happen at a random point in a wear window in this dataset,
so these sensors carry little information about their exact timing. The untuned model caught 1 of the 9.

## How much to trust this

- 68 test failures is a small sample; each one moves recall by about 1.5 points.
- The test set had been used once before (untuned model), so it is not wholly unseen by the project. Nothing was
  changed after this confirmation.
- The data is synthetic with rule-based failures. Real machines will differ, probably for the worse.
- Passing tests and a test-set score are **not** production validation.
- `/model/info` reads `artifacts/production/test_confirmation.json` (tied to the model hash). The metadata sealed
  inside the model file predates the confirmation and still says it was pending.
