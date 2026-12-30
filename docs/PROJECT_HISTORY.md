> **Historical notes** written phase by phase. For the current state see the [README](../README.md).

# Predictive Maintenance System

An end-to-end machine learning project that predicts whether an industrial machine is likely to fail, based on its operating and sensor measurements. The project is built **phase by phase**; this repository currently contains **Phases 1–10**: the ML model, REST API, PostgreSQL storage and React dashboard.

## Project objective

Build a binary classifier that predicts:

- `0` = no machine failure
- `1` = machine failure

The final system will include a trained ML model, a Python backend, a database and a React frontend.

| Phase | Content | Status |
|---|---|---|
| 1 | Dataset understanding & EDA | ✅ Done (this repository) |
| 2 | Data preprocessing & feature engineering | ✅ Done (this repository) |
| 3 | Model training & comparison | ✅ Done (this repository) |
| 4 | Model evaluation & error analysis | ✅ Done (this repository) |
| 5 | Model optimization & explainable AI | ✅ Done (this repository) |
| 6 | ML pipeline, model packaging & prediction engine | ✅ Done (this repository) |
| 7 | FastAPI backend ([how to run](#phase-7-rest-api)) | ✅ Done (this repository) |
| 8 | PostgreSQL integration ([how to run](../README.md)) | ✅ Done (this repository) |
| 9 | React frontend ([setup](../frontend/README.md)) | ✅ Done (this repository) |
| 10 | Full-stack integration ([test report](TEST_REPORT.md)) | ✅ Done (this repository) |
| 11 | Docker ([how to run](../README.md), [test report](TEST_REPORT.md)) | ✅ Done (this repository) |
| 12+ | Later phases | Not started |
| Pending | Held-out test confirmation of the tuned model | Not done |

## Dataset source

**AI4I 2020 Predictive Maintenance Dataset** — UCI Machine Learning Repository
<https://archive.ics.uci.edu/dataset/601/ai4i>

- 10,000 records, 14 columns (identifiers, machine type, 5 sensor measurements, the target `Machine failure`, and 5 failure-mode flags).
- The dataset is **synthetic** (created to resemble real industrial data).
- Only about **3.4 %** of records are failures, so the classes are strongly imbalanced.
- The raw file is stored at `data/raw/ai4i2020.csv` and must never be edited by hand.

## Technologies used

- Python 3.9+
- Jupyter Notebook
- pandas, NumPy
- Matplotlib, Seaborn
- scikit-learn (Pipeline, ColumnTransformer, scalers, encoders)
- imbalanced-learn (resampling inside pipelines)
- XGBoost (gradient-boosted trees)
- joblib (saving the fitted preprocessing pipeline)
- ucimlrepo (dataset download)

## Project folder structure

```
predictive-maintenance-system/
│
├── data/
│   ├── raw/
│   │   └── ai4i2020.csv                       # raw dataset (never modified)
│   └── processed/                             # Phase 2 outputs
│       ├── cleaned_dataset.csv                # 10,000 rows: Type + 5 sensors + target
│       ├── train.csv / test.csv               # stratified 80/20 split (before feature engineering)
│       ├── train_processed.csv / test_processed.csv   # model-ready (12 columns + target)
│       ├── preprocessing_pipeline.joblib      # fitted on TRAINING data only
│       ├── feature_list.json                  # inputs, engineered features, exclusions
│       ├── split_info.json                    # split settings and class counts
│       └── DATA_PREPARATION.md                # decisions and documentation
│
├── notebooks/
│   ├── 01_dataset_understanding_and_eda.ipynb # Phase 1
│   ├── 02_data_preprocessing.ipynb            # Phase 2
│   ├── 03_model_training.ipynb                # Phase 3
│   ├── 04_model_evaluation.ipynb              # Phase 4
│   └── 05_model_optimization_and_explainability.ipynb   # Phase 5
│
├── src/
│   ├── download_data.py                       # Phase 1: reproducible download
│   ├── preprocessing/                         # Phase 2: reusable preprocessing code
│   │   ├── config.py                          # column groups, random state, test size
│   │   ├── cleaning.py                        # validation + cleaning
│   │   ├── features.py                        # FeatureEngineer (stateless transformer)
│   │   ├── pipeline.py                        # build_preprocessor / build_model_pipeline
│   │   └── splitting.py                       # stratified train-test split
│   ├── models/                                # Phase 3: model training and comparison
│   │   ├── train.py                           # model definitions, pipelines, leak-free CV
│   │   └── model_comparison.py                # summaries and saving of experiment results
│   ├── evaluation/                            # Phase 4: evaluation and error analysis
│   ├── optimization/                          # Phase 5: search spaces, scoring, nested cross-validation
│   ├── explainability/                        # Phase 5: built-in / permutation importance, SHAP tools
│   └── ml/                                    # Phase 6: the production prediction engine (see src/ml/README.md)
│       ├── oof.py                             # out-of-fold scores (repeated stratified CV)
│       ├── metrics.py                         # threshold sweeps, costs, objectives, bootstrap
│       ├── error_analysis.py                  # segments, rule zones, explanations of errors
│       └── final_test.py                      # the ONLY code that reads the held-out test split
│
├── tests/
│   └── ml/                                    # Phase 6: pytest tests of the prediction engine
│
├── artifacts/
│   ├── production/                            # Phase 6: the packaged model, metadata, registry, archived versions
│   ├── experiments/                           # Phase 3 results (CSV + JSON; no saved models)
│   ├── evaluation/                            # Phase 4: dev results, frozen decision, final test, report
│   └── explainability/                        # Phase 5: importance tables, SHAP values, local explanations
│
├── visualizations/                            # 01-21 (Phases 1-3) + Phase 4 sub-folders:
│   ├── confusion_matrices/  precision_recall/  roc_curves/  threshold_analysis/
│   ├── error_analysis/  final_test/
│   └── optimization/  explainability/         # Phase 5
│
├── pytest.ini
├── requirements.txt
└── README.md
```

## Installing dependencies

From the project root folder:

```bash
# 1. (Recommended) create and activate a virtual environment
python -m venv venv

#    Windows:
venv\Scripts\activate
#    macOS / Linux:
source venv/bin/activate

# 2. Install the libraries
pip install -r requirements.txt
```

## Launching the notebook

```bash
jupyter notebook notebooks/01_dataset_understanding_and_eda.ipynb   # Phase 1
jupyter notebook notebooks/02_data_preprocessing.ipynb              # Phase 2 (run Phase 1 first only if data/raw is missing)
jupyter notebook notebooks/03_model_training.ipynb                  # Phase 3 (needs data/processed/train.csv from Phase 2; ~2-3 min)
jupyter notebook notebooks/04_model_evaluation.ipynb                # Phase 4 (needs Phases 2-3 outputs; ~2 min)
jupyter notebook notebooks/05_model_optimization_and_explainability.ipynb   # Phase 5 (~2 min using the saved tuning cache; set USE_CACHE=False to recompute, ~25+ min)
```

Run the cells from top to bottom (**Kernel → Restart & Run All**). The notebook uses paths relative to the `notebooks/` folder, so it should be opened from there or via the command above.

### Downloading the dataset again (optional)

The raw CSV is already included. If it is missing, the notebook downloads it automatically. You can also do it manually from the project root:

```bash
python src/download_data.py
```

This tries the `ucimlrepo` package first and falls back to the official UCI zip file, then checks that the data has 10,000 rows, 14 columns and the target column `Machine failure`.

## Using the Phase 2 preprocessing in later phases

```python
import sys; sys.path.append("src")
from preprocessing import build_model_pipeline, build_preprocessor

# Load the saved preprocessing pipeline (fitted on training data only)
import joblib
pipeline = joblib.load("data/processed/preprocessing_pipeline.joblib")

# For cross-validation / training, use ONE pipeline so every step is re-fitted
# on the training part of each fold only (no leakage):
model_pipeline = build_model_pipeline(model, sampler=None)   # sampler: optional resampler
```

Rules of this project: the test set is only used for final evaluation; failure-mode columns (`TWF`, `HDF`, `PWF`, `OSF`, `RNF`) and identifiers (`UDI`, `Product ID`) are never model inputs; resampling is only ever done inside the training part of a pipeline.

## Phase 3 results at a glance

Baseline models were compared with stratified, repeated 5-fold cross-validation **on the training data only** (the test set has not been used). See `artifacts/experiments/EXPERIMENT_SUMMARY.md`.

* Random Forest, Decision Tree and XGBoost are strong and close to each other (PR-AUC ≈ 0.86-0.90); Logistic Regression is far behind (≈ 0.5).
* Accuracy is misleading: a model that never predicts failure scores 96.6 %.
* No model has been tuned or saved as final; those steps come in later phases.

## Phase 4 results at a glance

Evaluation protocol: candidates compared on **out-of-fold training predictions**; model and thresholds **frozen** (`artifacts/evaluation/model_selection.json`) **before** the test set was opened; then evaluated once on the held-out test set. Full report: `artifacts/evaluation/evaluation_report.md`.

* Random Forest and Decision Tree are statistically tied on PR-AUC (≈ 0.90); XGBoost is slightly behind; Logistic Regression is far behind. The Random Forest was selected by a stated tie-break (finer threshold control).
* Primary operating point (Random Forest, threshold 0.305: "at most ~1 needless inspection per 200 healthy runs"): test recall 0.84, precision 0.89, 7 false alarms in 1,932 healthy runs (68 test failures, so wide uncertainty).
* About 15 % of failures (random / tool-wear-timing / unlabelled) cannot be detected from the sensors; this is the main remaining limit.
* The model's output is a **decision-support signal, not a guaranteed forecast** of machine failure.

## Phase 5 results at a glance

Hyperparameters were tuned with **nested cross-validation** (inner 3-fold search, outer 5-fold evaluation on the same folds as Phases 3-4), scoring by average precision. The test set was **not** used in this phase. Full report: `artifacts/experiments/optimization/OPTIMIZATION_REPORT.md`.

* **Random Forest:** small but consistent gain (held-out PR-AUC 0.899 -> 0.914, better in 5 of 5 folds) and much less over-fitting. **XGBoost:** tuning made it worse (0.885 -> 0.849). **Logistic Regression:** unchanged and far behind.
* **Selected candidate:** the tuned Random Forest (400 trees, depth 6), primary threshold **0.215** (recall ~0.85, precision ~0.91, ~23 false alarms per 8,000 runs on validation data). It is a candidate, not a final model: it has not been confirmed on the test set.
* The model relies on the **temperature gap, power, strain and rotational speed** (about 20 % of SHAP importance each), plus tool wear (~10 %). These are associations learned by the model, **not causes of failure**. Built-in tree importance proved unreliable (it gave 4.9 % of its credit to random noise in an unrestricted forest); permutation importance and SHAP agreed with each other.
* The tuning results are cached in `artifacts/experiments/optimization/cache/` (results only, no fitted models). XGBoost recomputed on another computer may differ slightly.

## Phase 6: the prediction engine

The model selected in Phase 5 (a tuned Random Forest) is packaged as a reusable engine that works outside Jupyter. **Full documentation: [`src/ml/README.md`](../src/ml/README.md)**.

```python
import sys; sys.path.insert(0, "src")
from ml import predict_failure

predict_failure({"Type": "M", "Air temperature [K]": 298.1, "Process temperature [K]": 308.6,
                 "Rotational speed [rpm]": 1551, "Torque [Nm]": 42.8, "Tool wear [min]": 0})
# {"predicted_class": 0, "predicted_label": "no alert", "failure_probability": 0.0009, "risk_category": "LOW", "model_version": "1.0.1", ...}
```

* **Artifact:** `artifacts/production/predictive_maintenance_model.joblib` + `model_metadata.json` (threshold, feature schema, metrics, versions, limitations) + `model_registry.json`; every version is preserved under `versions/` and is never overwritten.
* **Validation** of every input (missing values, wrong types, impossible values, unexpected machine type or fields, feature order) with readable error messages.
* **Risk categories** LOW / MEDIUM / HIGH / CRITICAL from documented score bands. The score is an **uncalibrated model score, not a real-world probability of failure** (the calibration table is in the docs).
* **Tests:** `python -m pytest` (150 tests, about 1.5 minutes; `-m "not slow"` skips the one that builds two model versions).
* **Rebuild:** `python src/ml/build_model.py --version 1.1.0 --reason "..."`: a written reason is required, an existing version is never overwritten.
* **Library compatibility:** a saved model only loads under the scikit-learn version that built it (the loader refuses otherwise, with the fix in the message). Version 1.0.1 was built with scikit-learn 1.10.0; see `src/ml/README.md`.
* **Status:** validated on the training split only; confirmation on the held-out test set is still pending.
