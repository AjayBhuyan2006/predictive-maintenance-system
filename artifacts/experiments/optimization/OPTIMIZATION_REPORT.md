# Phase 5 Report: Model Optimization and Explainable AI

> **These outputs are decision-support signals, not guaranteed forecasts of machine failure.** The explanations describe how the model uses its inputs and do **not** establish what causes machines to fail.

## 1 What tuning achieved

| Model | Best hyperparameters (final search on all training rows) | Held-out PR-AUC: baseline → tuned | Verdict |
|---|---|---|---|
| **Random Forest** | 400 trees, `max_depth` 6, `min_samples_leaf` 2, `min_samples_split` 2, all features per split, no class weight | 0.899 → **0.914** (+0.014, interval +0.006 to +0.022; better in 5 of 5 folds) | **Small, consistent improvement**; much less over-fitting (train-vs-held-out gap 0.100 → 0.034) |
| **XGBoost** | 100 rounds, depth 5, learning rate 0.05, subsample 0.8, `min_child_weight` 3, no re-weighting | 0.885 → 0.849 (**−0.035**, interval −0.065 to −0.010) | **Tuning hurt**: the search picked a different setting in almost every fold, a sign of tuning noise |
| **Logistic Regression** | `C` = 1, L2 penalty, no class weight | 0.535 → 0.533 | No change; stays far behind |

Errors on held-out data (per 8,000 rows; 271 failures), tuned Random Forest vs its baseline: at the default threshold **48 vs 54 missed failures and 6 vs 7 false alarms**; at the objective-A threshold **39 vs 43 missed failures but 36 vs 29 false alarms**. The gain is real but modest in operational terms. It was measured with **nested cross-validation**, so it is not inflated by the tuning.

## 2 What drives the predictions (tuned Random Forest)
- The model relies on four inputs of roughly equal weight (≈ 20 % of SHAP importance each): the **temperature gap** (`temp_diff`), **power** (torque × speed), **strain** (tool wear × torque) and **rotational speed**; **tool wear** adds about 10 %.
- **Temperature** matters only as the *gap* between process and air temperature (a gap below ≈ 8.6 K pushes toward failure); the absolute levels have no effect on their own.
- **Torque** acts through power and strain, not alone; **low speed** pushes toward failure; **tool wear beyond ≈ 200 min** raises risk modestly.
- The model learned **sharp thresholds** that mirror the rules documented for this synthetic dataset.
- **Methods differ.** Built-in importance understated the temperature gap (5.6 % vs 20-22 %) and, in a flexible forest, gave 4.9 % of its credit to pure noise; permutation importance and SHAP agreed with each other. Different models (XGBoost, Logistic Regression) credit the features differently. Importance describes the model, not the machine.

## 3 Threshold (validation data only)
For the stated objective **"warn about as many failures as possible while keeping needless inspections under about 1 in 200 healthy runs"** the tuned Random Forest's threshold is **0.215**. On validation data it gives recall **0.85** (95 % CI 0.81-0.89), precision **0.91** and about **23 false alarms per 8,000 runs** (0.30 %). It was chosen as the median of 300 bootstrap re-selections, so that it keeps a margin below the false-alarm budget. Alternatives: **0.395** (alerts ≥ 95 % real; recall 0.83) and **0.535** (best F1; recall 0.82, precision 0.99). Thresholds are model-specific and must be re-derived if the model is retrained.

## 4 Selected final candidate
**The tuned Random Forest**, with the hyperparameters above and primary threshold 0.215. It leads on validation performance, failure detection and generalisation; XGBoost and Logistic Regression are clearly worse. It is a **candidate**, not a final model: the held-out test set has not been used in Phase 5 (it was opened once in Phase 4 for the baseline forest, so a further evaluation will be a second use and should be reported as a confirmation, not as an untouched estimate).

## 5 Remaining weaknesses
- **A ceiling on detection remains.** Random failures, tool-wear failures at a random moment and failures with no recorded mode cannot be recognised from the sensors (Phase 4); tuning does not change that. The tuned forest still sees tool-wear failures only as "this tool is worn".
- **The improvement is small** (+0.014 PR-AUC), and its ROC-AUC did not improve. Differences this size need ample data to confirm: only 271 failures in training.
- **Tuning is noisy** for flexible models with this little data (XGBoost got worse); the search spaces were deliberately small, and a different or larger search might behave differently.
- **Synthetic data.** The model recovered clean rules (thresholds at 8.6 K, 1,380 rpm, 3,500/9,000 W, ≈ 11,000, 200 min). Real equipment will not be this tidy.
- **Explanations are associations**, are shared among correlated features, and partial-dependence plots can show unrealistic input combinations (as with rotational speed).
- **Thresholds** come from models trained on 6,400 rows and are applied to a model trained on 8,000; scores are not calibrated probabilities.

## 6 Checklist
- [x] Existing phases inspected; same inputs, folds and objectives reused
- [x] Hyperparameter tuning of Random Forest and XGBoost (`RandomizedSearchCV`) and Logistic Regression (`GridSearchCV`), with stratified inner cross-validation and PR-AUC as the scoring strategy, never on the test set
- [x] Honest measurement of tuning with nested cross-validation
- [x] Built-in, permutation (model inputs and raw inputs) and cross-model importance, plus a noise test of built-in importance
- [x] SHAP summary, bar, local (individual) and dependence plots; influence of temperature, torque, speed and tool wear explained, without causal claims
- [x] Baseline vs optimized comparison (recall, precision, F1, PR-AUC, ROC-AUC, false negatives, false positives)
- [x] Threshold re-derived with the optimized model on validation data and saved
- [x] One final candidate selected with stated criteria (not accuracy)
- [x] Best hyperparameters, importance results, SHAP outputs and comparison reports saved; no model saved; test set not used
- [x] No backend, no frontend

---

---
## Appendix: where to find the evidence
| Item | File |
|---|---|
| Final selection (model, hyperparameters, thresholds, status) | `artifacts/experiments/optimization/final_selection.json` |
| Best hyperparameters of all three tuned models | `artifacts/experiments/optimization/best_hyperparameters.json` |
| Baseline vs tuned comparison, paired bootstrap, generalisation, scorecard | `artifacts/experiments/optimization/*.csv` |
| Full search tables (every setting tried) | `artifacts/experiments/optimization/search_results_*.csv` |
| Cached tuning results (scores, settings, importances; no models) | `artifacts/experiments/optimization/cache/` |
| Feature importance, SHAP values, local explanations | `artifacts/explainability/` |
| Figures | `visualizations/optimization/`, `visualizations/explainability/` |
| Notebook | `notebooks/05_model_optimization_and_explainability.ipynb` |

*The cache was built on one computer; XGBoost results recomputed elsewhere may differ slightly (Phase 4 showed XGBoost is not bit-for-bit reproducible across library versions). The Random Forest, Decision Tree and Logistic Regression results reproduced exactly across computers.*
