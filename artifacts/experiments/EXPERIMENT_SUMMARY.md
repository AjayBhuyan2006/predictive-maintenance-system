# Phase 3 Experiment Summary

**Status: EXPERIMENTAL.** Baseline models, no hyper-parameter tuning, **not production-ready**. No model is saved.
The test set was **not used**. Generated from the saved CSVs; produced by `notebooks/03_model_training.ipynb`.

## Setup
* Data: `data/processed/train.csv` — 8,000 rows, 271 failures (3.39 %); 12 model inputs from the Phase 2 pipeline. MD5 of the file: `528a0d31a13012c2d2a644c9204f1eab`.
* Cross-validation: stratified 5-fold, repeated 3 times (15 folds), `random_state=42`, identical folds for every model.
* Pipeline per model: feature engineering → one-hot `Type` → (StandardScaler for Logistic Regression only) → [resampler] → model. Everything is re-fitted inside every fold.
* Primary imbalance handling: class weights. Also compared: none, random oversampling inside the pipeline.
* Metrics for the failure class at threshold 0.5 (accuracy, precision, recall, F1) plus threshold-free ROC-AUC and PR-AUC. Training time = mean seconds per fold on the machine that ran it (relative comparison only).

## Main comparison (class-weighted models, mean over 15 folds)
| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC (± std) | Train time (s) |
|---|---|---|---|---|---|---|---|
| Baseline: always 'no failure' | 0.966 | 0.000 | 0.000 | 0.000 | 0.500 | 0.034 ± 0.000 | 0.015 |
| Baseline: random (class ratio) | 0.933 | 0.039 | 0.041 | 0.040 | 0.503 | 0.034 ± 0.001 | 0.008 |
| Logistic Regression | 0.874 | 0.198 | 0.888 | 0.324 | 0.945 | 0.510 ± 0.059 | 0.027 |
| Decision Tree | 0.951 | 0.402 | 0.915 | 0.558 | 0.944 | 0.839 ± 0.049 | 0.029 |
| Random Forest | 0.992 | 0.960 | 0.812 | 0.878 | 0.979 | 0.893 ± 0.029 | 1.757 |
| XGBoost | 0.988 | 0.816 | 0.820 | 0.817 | 0.975 | 0.864 ± 0.037 | 0.167 |

Accuracy alone is misleading: the do-nothing baseline has 0.966 accuracy and catches no failures.

## PR-AUC by imbalance handling
| Model | Original | Class weights | Oversampling |
|---|---|---|---|
| Logistic Regression | 0.542 | 0.510 | 0.507 |
| Decision Tree | 0.892 | 0.839 | 0.827 |
| Random Forest | 0.901 | 0.893 | 0.894 |
| XGBoost | 0.865 | 0.864 | 0.888 |

Imbalance handling mostly moves the precision/recall trade-off at the 0.5 threshold; it does not change ranking quality much for the tree-based models.

## Current candidates (not final)
1. **Random Forest** — best and most stable PR-AUC (≈ 0.89–0.90).
2. **Decision Tree** — tied with the forest when not class-weighted (≈ 0.89); fast and readable.
3. **XGBoost** — competitive (≈ 0.86–0.89); most tuning headroom.
4. Logistic Regression — clearly behind (≈ 0.5); linear baseline only.

Differences among the top three are within cross-validation noise (std ≈ 0.03).

## Key insights
* HDF / PWF / OSF failures (≈ 85 % of failures) are caught almost completely by tree-based models.
* Random failures (RNF) are unpredictable by definition; tool-wear failures (TWF) happen at a random moment once wear is 200–240 min, so they can only be caught by flagging many worn tools (precision cost). This caps precise models' recall at ≈ 0.8.
* The decision threshold (cost of a missed failure vs a false alarm) matters more than further model tuning.

## Caveats
Synthetic dataset (scores will not transfer directly to real machines); 271 training failures (noisy comparisons); selection of the best imbalance setting per model used the same CV folds (slightly optimistic).

## Files
`model_comparison.csv`, `imbalance_comparison.csv`, `cv_fold_scores.csv`, `oof_predictions.csv`, `paired_comparison.csv`, `threshold_diagnostic.csv`, `failure_mode_recall.csv`, `experiment_metadata.json`.
