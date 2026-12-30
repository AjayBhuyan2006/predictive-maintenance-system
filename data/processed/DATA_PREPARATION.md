# Data Preparation Documentation (Phase 2)

Generated from `notebooks/02_data_preprocessing.ipynb`. Code lives in `src/preprocessing/`.

## 1. Inputs and exclusions
| Column(s) | Decision | Reason |
|---|---|---|
| `UDI`, `Product ID` | Excluded | Identifiers; describe the row, not the machine's behaviour; `Product ID` is unique per row and its first letter duplicates `Type` |
| `TWF`, `HDF`, `PWF`, `OSF`, `RNF` | Excluded | Target leakage: part of the definition of `Machine failure`; unknown at prediction time. (Failure rate is 94.8 % when any flag is 1 vs 0.09 % when none is.) |
| `Type` | Kept (one-hot) | Known in advance; failure rate L 3.9 % / M 2.8 % / H 2.1 % |
| Air temp., process temp., speed, torque, tool wear | Kept | Physical operating measurements |
| `Machine failure` | Target | |

## 2. Cleaning decisions
No rows were removed or imputed. Missing values: none. Duplicates: none (also none when IDs are ignored). Invalid values: none.
Sensors cast to `float64`; `Type` stripped/upper-cased (defensive). Outliers in speed/torque kept (genuine, Phase 1).
27 rows with inconsistent target/failure-mode flags (9 failures with no mode; 18 `RNF=1` rows labelled non-failure) were **kept and documented as label noise**; the target remains `Machine failure` as supplied.

## 3. Train-test split
80 % / 20 %, stratified on `Machine failure`, `random_state = 42`.

| Set | Rows | Healthy | Failures | Failure % |
|---|---|---|---|---|
| Full | 10,000 | 9,661 | 339 | 3.39 |
| Train | 8,000 | 7,729 | 271 | 3.39 |
| Test | 2,000 | 1,932 | 68 | 3.40 |

The split was made **before** any data-driven decision. The test set was saved to disk and deleted from memory until the final verification step; it was never used for feature selection, scaling statistics, resampling or model comparison.

## 4. Feature engineering (all computed from the same row's sensors; stateless)
| Feature | Formula | Reason |
|---|---|---|
| `temp_diff` | process temp − air temp | Heat dissipation depends on the gap, not the absolute temperatures |
| `power_w` | torque × rpm × 2π/60 | Speed and torque are inversely related (−0.88); power combines them and fails at both extremes |
| `strain` | tool wear × torque | Worn tool + heavy torque = overstrain |
| `wear_over_200` | tool wear ≥ 200 min | Threshold effect: failure rate 2.4 % below vs 15.5 % at/above 200 min (training data) |

Evidence (5-fold CV on training data, PR-AUC): shallow decision tree 0.534 → 0.864; logistic regression 0.469 → 0.542.
Rejected ideas: all pairwise products/polynomials, torque/rpm, log(rpm), Type × wear interactions, time features.
**Caveat:** the dataset is synthetic and its failure rules use exactly these combinations, so the gain is probably larger than on real data.

## 5. Encoding and scaling
* `Type`: one-hot with fixed categories `[L, M, H]`; unknown category → all zeros.
* `StandardScaler` on the 8 continuous columns (5 sensors + `temp_diff`, `power_w`, `strain`), fitted on training data only. `wear_over_200` and the `Type` dummies are not scaled.
* Trees are invariant to scaling (identical CV scores and predictions shown); linear/distance-based models and SMOTE need it (logistic regression: 1,099 vs 44 optimiser iterations).

## 6. Final model inputs (12 columns)
`Air temperature [K]`, `Process temperature [K]`, `Rotational speed [rpm]`, `Torque [Nm]`, `Tool wear [min]`, `temp_diff`, `power_w`, `strain`, `wear_over_200`, `Type_L`, `Type_M`, `Type_H`

## 7. Class imbalance
Natural distribution is saved (28.5 : 1). Compared with 5-fold CV on training data, resampling inside the pipeline:

| Strategy (decision tree, depth 5) | PR-AUC | Recall | Precision |
|---|---|---|---|
| Original | 0.864 | 0.838 | 0.950 |
| Class weights | 0.784 | 0.915 | 0.408 |
| Random oversampling | 0.817 | 0.937 | 0.413 |
| SMOTE | 0.774 | 0.908 | 0.373 |
| SMOTE-NC | 0.787 | 0.934 | 0.385 |

No strategy improved PR-AUC; they mainly moved recall up and precision down (equivalent to lowering the decision threshold). Plain SMOTE created 1,318 rows with invalid fractional `Type` dummies and interpolates engineered features inconsistently, so **SMOTE is not justified**. Nothing is resampled in the saved data. Phase 3 should compare original / class weights / oversampling-in-pipeline / threshold tuning by CV on the training set.

## 8. Leakage-prevention checklist
- [x] Failure-mode columns excluded (demo: recall 0.97 / precision 1.00 with them vs recall 0.35 without)
- [x] Identifiers excluded
- [x] No target-derived features; `FeatureEngineer` is stateless and ignores `y`
- [x] Stratified split before any data-driven decision; no train/test row overlap
- [x] Test set untouched until final transform-only verification
- [x] Scaler and encoder fitted on training data only, inside a Pipeline; `Type` categories fixed
- [x] Resampling only inside the training part of a pipeline (demo: PR-AUC 0.99 if done before CV vs 0.64 inside)
- [x] Feature and strategy comparisons done by CV on training data only
- [ ] Residual (documented, low): Phase 1 EDA looked at all rows descriptively; synthetic-data optimism; 27 noisy labels

## 9. Files in this folder
`cleaned_dataset.csv`, `train.csv`, `test.csv`, `train_processed.csv`, `test_processed.csv`, `preprocessing_pipeline.joblib`, `feature_list.json`, `split_info.json`, `DATA_PREPARATION.md`.
For cross-validation use `train.csv` with `build_model_pipeline(...)`, **not** `train_processed.csv` (its scaler was fitted on all training rows).
