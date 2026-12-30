# Phase 4 Evaluation Report: Random Forest (frozen candidate)

> **Reminder: the outputs of this system are decision-support signals, not guaranteed forecasts of machine failure.** A score indicates that a machine-run resembles past failures; it does not promise that a failure will or will not occur. Every threshold below is a statement about how many unnecessary inspections are tolerated in exchange for earlier warnings.

## 12.1 Answers to the five questions
*(Development results come from out-of-fold predictions on the training data; test results are reported separately in 12.2.)*

**1. Which model performs best?**
There is **no statistically meaningful winner between the Random Forest and the Decision Tree**: PR-AUC 0.901 vs 0.902, with a 95 % interval for the difference of −0.015 to +0.010. XGBoost is slightly behind (0.888; difference −0.017, borderline significant) and the Logistic Regression reference is far behind (0.538). We **selected the Random Forest** by a stated tie-break (finer threshold control: 1,495 distinct scores vs 32 for the tree), not because it is demonstrably more accurate. The Decision Tree is a valid, simpler, more explainable alternative.

**2. Which model detects failures most effectively?**
At the **same false-alarm budget (objective A)** the three candidates are indistinguishable: recall 0.835–0.849. XGBoost shows the highest recall at the default threshold (0.83 vs 0.80), but only because its default threshold is more lenient, and it pays with ~5× as many false alarms. At a very high recall target (≥ 0.90) all models become very costly (291–427 false alarms per 8,000 runs).

**3. Which model produces fewer false alarms?**
The **Random Forest and Decision Tree** are equally economical (about 5–6 false alarms to reach recall 0.80; 47–54 for 0.85; 291–326 for 0.90). **XGBoost is the least economical** at higher recall (123 false alarms for recall 0.85; 427 for 0.90).

**4. Which threshold is suitable for the stated objective?**
There is no universal threshold. For the stated primary objective, **"warn about as many failures as possible while keeping needless inspections under about one per 200 healthy machine-runs" (objective A), the Random Forest's threshold is 0.305**. In development it gave recall 0.84, precision 0.88 and about 32 false alarms per 8,000 runs; on the test set recall 0.84, precision 0.89 and 7 false alarms among 1,932 healthy runs. Alternatives:

| If the priority is ... | Objective | Random Forest threshold | Expected behaviour (development) |
|---|---|---|---|
| Alerts must almost always be real | C | 0.435 | recall 0.82, precision 0.95, ~11 false alarms |
| Balanced precision and recall | B | 0.555 | recall 0.80, precision 0.99, ~2 false alarms |
| Maximum coverage regardless of cost | D | 0.070 | recall 0.90, precision 0.46, ~290 false alarms |

These thresholds belong to *this* Random Forest. If the model is re-trained, they must be re-derived. Thresholds defined by a **recall target** were shown to be unstable (false alarms swing between 7 and 215 for "recall ≥ 0.85"), so a **false-alarm budget or precision requirement** is the safer way to specify them.

**5. Remaining weaknesses**
- **A ceiling on detection.** About 15 % of failures (tool-wear failures at a random moment between 200 and 240 minutes, random failures, and failures with no recorded mode) are not distinguishable from healthy machines by their sensors. At the primary threshold the model catches **none** of the 41 such failures in development and misses 8 of 9 tool-wear failures on the test set. Tuning cannot fix this; only new information (for example, tool condition measurements) could.
- **Tool wear ≥ 200 min is the hard region:** recall 0.65 and a false-alarm rate about 10× higher than elsewhere.
- **Boundary cases.** Rows at the exact 8.6 K boundary (and other rule boundaries) are labelled by floating-point rounding; they cause both misses and false alarms.
- **Small samples.** 271 development failures and only 68 test failures give wide uncertainty (about ±0.08–0.10 in recall). Machine type H has just 16 development failures, so conclusions about type H are tentative.
- **Synthetic data.** AI4I's failures follow fixed rules on sensor combinations, which makes them unusually learnable. Real machines will not behave this cleanly.
- **Scores are not calibrated probabilities**, and the cost ratios in section 6 are assumptions rather than measured costs.
- **Threshold transfer.** Thresholds were derived from models trained on 6,400 rows and applied to a model trained on 8,000. It worked here (test results matched), but should be re-checked after any retraining.
- **Alarm fatigue and drift** were not studied: this analysis cannot say how operators respond to alerts or how the sensors will change over time.

## 12.2 Final test results (separate from the development results above)
The frozen Random Forest was evaluated once on the 2,000-row held-out test set at the five frozen thresholds. At the primary threshold (A = 0.305): **recall 0.838 (57 of 68 failures, 95 % CI 0.73–0.91), precision 0.891 (57 of 64 alerts, CI 0.79–0.95), 7 false alarms, 11 missed failures.** Test PR-AUC was 0.894 (CI 0.83–0.95) and ROC-AUC 0.972. All development expectations fell inside the test confidence intervals, so the development procedure gave an honest forecast of test performance. With only 68 test failures, small differences between operating points are not meaningful.

## 12.3 Checklist
- [x] Confusion matrices for the candidate models (default threshold and operating points), with TP / TN / FP / FN explained and the importance of false negatives
- [x] Precision and recall analysis, with the business trade-off and why raising recall raises false positives
- [x] Precision-recall curves, Average Precision (with bootstrap intervals) and threshold comparison plots
- [x] ROC curves, ROC-AUC, and the limitations of ROC-AUC for imbalanced data (demonstrated)
- [x] Threshold optimisation: sweeps, four explicit maintenance objectives, cost sensitivity, stability under resampling
- [x] Error analysis: false positives, false negatives, sensor patterns, machine types, operating conditions, example records
- [x] Development and final test results clearly separated; decision frozen and verified before the single test evaluation
- [x] Figures saved in `visualizations/{confusion_matrices, precision_recall, roc_curves, threshold_analysis}` (plus `error_analysis`, `final_test`)
- [x] Reports saved in structured form in `artifacts/evaluation/`
- [x] No backend, no frontend, no fitted model saved

---

---
## Appendix: where to find the evidence
| Item | File |
|---|---|
| Frozen decision (model, thresholds, evidence fingerprints) | `artifacts/evaluation/model_selection.json` |
| Development results (all models, all thresholds) | `artifacts/evaluation/dev_*.csv` |
| Final test results (single evaluation) | `artifacts/evaluation/final_test_metrics.csv`, `final_test_results.json`, `final_test_failure_modes.csv` |
| Run metadata and protocol statement | `artifacts/evaluation/evaluation_metadata.json` |
| Notebook with full explanations | `notebooks/04_model_evaluation.ipynb` |
| Figures | `visualizations/{confusion_matrices, precision_recall, roc_curves, threshold_analysis, error_analysis, final_test}/` |

*Development and test results are kept in separate files. No fitted model has been saved: finalising and persisting a model is a later-phase decision.*
