# `ml`: the production prediction engine

Turns the model selected in Phase 5 (a tuned Random Forest) into code that works **outside Jupyter**: validate the input, compute the features, score the machine-run, and return a failure alert, a score and a risk category.

> **The outputs are decision-support signals, not guaranteed forecasts of machine failure.** The "failure probability" is an **uncalibrated model score** (see [section 6](#6-risk-categories-and-the-limits-of-the-probability)). The explanations describe how the *model* uses its inputs, not what *causes* failures.

| File | Purpose |
|---|---|
| `predictor.py` | The prediction functions: `predict_failure`, `predict_failure_probability`, `classify_machine_risk` |
| `validation.py` | Input validation with readable error messages |
| `preprocessing.py` | The feature engineering and the unfitted pipeline (identical to Phase 2) |
| `model_loader.py` | Loads the saved model, checks its checksum, exposes thresholds, schema and version |
| `explainability.py` | `explain_prediction`: the most influential features (SHAP). Separate on purpose; needs the optional `shap` package |
| `build_model.py` | Builds a new versioned artifact (used for retraining) |

---

## 1. Quick start

Run Python from the project root. The package lives in `src/`, so make it importable:

```python
import sys
sys.path.insert(0, "src")          # or: set PYTHONPATH=src (Windows) / export PYTHONPATH=src (Linux, macOS)

from ml import predict_failure

result = predict_failure({
    "Type": "H",
    "Air temperature [K]": 304.0,
    "Process temperature [K]": 313.2,
    "Rotational speed [rpm]": 1271,
    "Torque [Nm]": 68.6,
    "Tool wear [min]": 161,
})
print(result)
```

```json
{
  "predicted_class": 1,
  "predicted_label": "failure alert",
  "failure_probability": 0.8086,
  "risk_category": "CRITICAL",
  "model_version": "1.0.1",
  "objective": "A",
  "alert_threshold": 0.215,
  "warnings": []
}
```

## 2. Loading the model

Every prediction function loads the model automatically the first time (about a second) and reuses it afterwards. To load it yourself:

```python
from ml import load_model, model_info

model = load_model()                      # the current model: artifacts/production/
model.version                             # "1.0.1"
model.thresholds                          # {"A": 0.215, "B": 0.535, "C": 0.395}
model.pipeline                            # the fitted scikit-learn Pipeline
pinned = load_model(version="1.0.1")      # a specific version from artifacts/production/versions/ (see section 8)
model_info()                              # short summary: version, thresholds, risk bands, validation metrics, limitations
```

`load_model` checks the SHA-256 of `predictive_maintenance_model.joblib` against `model_metadata.json` **before** opening it, and raises `ModelIntegrityError` if the file was changed or damaged, or `ModelNotFoundError` if files are missing. It also **refuses to load a model that was built with a different scikit-learn version** (`ModelCompatibilityError`, with the exact fix in the message), see below.

> **A saved model belongs to one scikit-learn version.** A Random Forest is saved together with scikit-learn's internal tree structures, and these change between versions: a model built with 1.9.1 crashes when opened by 1.10.0 (`TypeError: __cinit__() takes exactly 4 positional arguments`), and in other cases it might load and quietly give different answers. So the loader compares the version recorded in the metadata with the installed one and **refuses on a mismatch**. Fix it in one of two ways: install the scikit-learn version named in the message, or rebuild the model on this computer (section 9). `load_model(allow_version_mismatch=True)` overrides the check at your own risk. For deployment, pin the exact library versions listed in `model_metadata.json`.

> **Security:** `.joblib` files are Python pickles. Loading an untrusted pickle can run arbitrary code. Only load artifacts you built or received from a source you trust.

## 3. Making predictions

| Function | Returns |
|---|---|
| `predict_failure(input_data, objective=None)` | The full result (class, score, risk, version, threshold, warnings) |
| `predict_failure_probability(input_data)` | Only the score (a float; a list of floats for several machine-runs) |
| `classify_machine_risk(input_data)` | The risk category with its documented definition and the score |
| `explain_prediction(input_data, top_n=5)` | The most influential features (section 7) |

**One dict in, one result out. A list of dicts or a DataFrame in, a list of results out:**

```python
import pandas as pd
from ml import predict_failure, predict_failure_probability

results = predict_failure(pd.DataFrame([record1, record2, record3]))     # a list of three results
scores = predict_failure_probability([record1, record2])                  # a list of two floats, e.g. [0.0009, 0.8086]
```

**Objectives.** The alert threshold depends on the maintenance objective chosen in Phases 4-5. The default is **A**.

| Objective | Alert threshold | Meaning | Validation recall | Validation precision | Missed / false alarms per 8,000 |
|---|---|---|---|---|---|
| **A** | 0.215 | Inspection-budget early warning: at most ~0.5 % of healthy runs raise a false alarm; catch as many failures as possible (default) | 0.85 | 0.91 | 40 / 23 |
| **B** | 0.535 | Balanced: maximise F1 | 0.82 | 0.99 | 49 / 3 |
| **C** | 0.395 | Alarm-trust first: precision of at least 0.95 | 0.83 | 0.96 | 46 / 10 |

```python
predict_failure(record)                    # objective A (default): alert if score >= 0.215
predict_failure(record, objective="C")     # stricter: alert if score >= 0.395
```

## 4. Expected input format

One machine-run has **six** inputs. Names may be given as written below or with the snake_case alias. Order does not matter.

| Feature | Alias | Type | Valid values (physical sanity limits) | Range seen in training |
|---|---|---|---|---|
| `Type` | `type` | text | one of L, M, H (case and spaces ignored) | L, M, H |
| `Air temperature [K]` | `air_temperature_k` | number | ≥250 and ≤350 K | 295.3 to 304.5 |
| `Process temperature [K]` | `process_temperature_k` | number | ≥250 and ≤400 K | 305.7 to 313.8 |
| `Rotational speed [rpm]` | `rotational_speed_rpm` | number | >0 and ≤20000 rpm | 1168 to 2886 |
| `Torque [Nm]` | `torque_nm` | number | >0 and ≤1000 Nm | 3.8 to 76.6 |
| `Tool wear [min]` | `tool_wear_min` | number | ≥0 and ≤5000 min | 0 to 253 |

Rules enforced before anything is scored (all problems are reported together in one `InputValidationError`):

- **Required:** all six features. No default values are ever assumed.
- **Missing values:** `None`, `NaN` and empty text are rejected.
- **Numbers must be numbers:** text such as `"42,8"`, booleans and non-finite values are rejected (no silent conversion).
- **Invalid values:** physically impossible values (for example torque ≤ 0 or process temperature not above air temperature) are rejected.
- **Machine type:** must be `L`, `M` or `H`; lower case and surrounding spaces are normalised (a warning notes it).
- **No extra fields.** In particular the failure-mode flags (`TWF`, `HDF`, `PWF`, `OSF`, `RNF`), the target (`Machine failure`) and the identifiers (`UDI`, `Product ID`) are refused: they are not model inputs, and the flags would be data leakage.
- **Feature order** is fixed internally; dicts and DataFrame columns may come in any order.
- **Warnings, not errors:** a value (or the process-air temperature gap) that is valid but **outside the range seen in training** is returned in `warnings`, because the model is then extrapolating.

```python
from ml import predict_failure, InputValidationError
try:
    predict_failure({**record, "Type": "X", "Torque [Nm]": -5, "TWF": 1})
except InputValidationError as error:
    print(error)          # error.errors is the same list of messages
```

```text
Input validation failed (3 problems):
  - Row 0: unexpected field 'TWF' (failure-mode flag: part of the target definition (data leakage); it must not be sent).
  - Row 0: 'Type' has unexpected value 'X'; allowed values are ['L', 'M', 'H'].
  - Row 0: 'Torque [Nm]' must be greater than 0 and at most 1000 Nm (physical sanity limits), got -5.
```

## 5. Expected output format

`predict_failure` returns (per machine-run) a plain dict, ready to be turned into JSON:

| Field | Type | Meaning |
|---|---|---|
| `predicted_class` | int | `1` = failure alert (score ≥ threshold), `0` = no alert |
| `predicted_label` | str | `"failure alert"` or `"no alert"` |
| `failure_probability` | float 0-1 | The model's score. **Not a calibrated real-world probability.** |
| `risk_category` | str | `LOW`, `MEDIUM`, `HIGH` or `CRITICAL` (section 6) |
| `model_version` | str | The model that produced the result, e.g. `"1.0.1"` |
| `objective`, `alert_threshold` | str, float | The maintenance objective and the threshold it implies |
| `warnings` | list of str | For example inputs outside the training range (empty when everything is typical) |

`classify_machine_risk` returns `risk_category`, `risk_description`, `failure_probability`, `model_version`, `warnings`. `predict_failure_probability` returns just the number.

A typical machine:

```json
{
  "predicted_class": 0,
  "predicted_label": "no alert",
  "failure_probability": 0.0009,
  "risk_category": "LOW",
  "model_version": "1.0.1",
  "objective": "A",
  "alert_threshold": 0.215,
  "warnings": []
}
```

## 6. Risk categories and the limits of the probability

The risk category is defined by **documented score bands** (stored in `model_metadata.json`). The alert threshold (objective A, 0.215) and the precision-first threshold (objective B, 0.535) are band edges, so a machine is alerted exactly when it is `HIGH` or `CRITICAL`.

| Category | Score band | Alert? | Observed in out-of-fold validation (8,000 rows) |
|---|---|---|---|
| **LOW** | 0 to < 0.05 | no alert | 17 of 7,393 (0.2 %) |
| **MEDIUM** | 0.05 to < 0.215 | no alert | 23 of 353 (6.5 %) |
| **HIGH** | 0.215 to < 0.535 | alert | 9 of 29 (31.0 %) |
| **CRITICAL** | 0.535 to 1 | alert | 222 of 225 (98.7 %) |

### Why the "probability" must not be read as a real-world chance of failure

The score is the share of the forest's 400 trees that vote "failure" for the machine-run. It **ranks** machines well (held-out PR-AUC 0.9136) but it was **never calibrated**. The table compares score bins with what actually happened in validation:

| Score bin | Machine-runs | Real failures | Observed failure rate | Mean score |
|---|---|---|---|---|
| 0.000 to 0.050 | 7,393 | 17 | 0.2 % | 0.00 |
| 0.050 to 0.100 | 303 | 20 | 6.6 % | 0.07 |
| 0.100 to 0.215 | 50 | 3 | 6.0 % | 0.14 |
| 0.215 to 0.300 | 10 | 3 | 30.0 % | 0.24 |
| 0.300 to 0.395 | 9 | 3 | 33.3 % | 0.33 |
| 0.395 to 0.535 | 10 | 3 | 30.0 % | 0.47 |
| 0.535 to 0.700 | 8 | 5 | 62.5 % | 0.55 |
| 0.700 to 0.900 | 9 | 9 | 100.0 % | 0.82 |
| 0.900 to 1.000 | 208 | 208 | 100.0 % | 0.99 |

Take care:

- A score of 0.40 does **not** mean "40 % chance of failure": in validation, runs scoring 0.3-0.4 failed about a third of the time and runs scoring 0.1-0.2 about 6 %. The relationship is monotone (a higher score is a higher risk) but not one-to-one.
- The observed rates come from **one dataset in which 3.4 % of machine-runs fail**. In a plant with a different failure rate they would be different. They are also **synthetic-data** rates.
- **The middle bins are tiny.** The forest is confident about most machines: 7,393 of 8,000 validation runs score below 0.05 and 208 score above 0.9, so each bin between 0.215 and 0.9 holds only 8-10 machine-runs (the whole `HIGH` band: 29). Their observed rates (30 %, 33 %, 63 %, ...) are very rough, a few runs more or fewer would move them by 10 points or more. Read them as "clearly above the base rate, not 100 %", not as precise values.
- Roughly 15 % of failures (random failures, tool-wear failures at a random moment, failures with no recorded cause) cannot be recognised from these sensors, so a `LOW` score is **not** a guarantee of safety: 17 of the 7,393 validation runs in the `LOW` band were real failures.
- Use the categories as **triage**: which machines to look at first. Do not report the score as "the probability that this machine will fail". If calibrated probabilities are needed, calibrate on validation data (for example isotonic regression) and validate again.

## 7. Prediction explanations (optional)

```python
from ml import explain_prediction           # needs: pip install shap
explanation = explain_prediction(record, top_n=3)
```

```json
{
  "failure_probability": 0.8086,
  "base_value": 0.0338,
  "top_features": [
    {
      "feature": "power_w",
      "value": 9130.578280736207,
      "contribution": 0.5588,
      "direction": "raises the failure score",
      "engineered_from": "Torque [Nm] * Rotational speed [rpm] * 2*pi/60 [W]"
    },
    {
      "feature": "strain",
      "value": 11044.599999999999,
      "contribution": 0.2198,
      "direction": "raises the failure score",
      "engineered_from": "Tool wear [min] * Torque [Nm]"
    },
    {
      "feature": "Type_L",
      "value": 0.0,
      "contribution": -0.1314,
      "direction": "lowers the failure score"
    }
  ],
  "other_features_total": 0.1275,
  "model_version": "1.0.1",
  "note": "Contributions describe how the model uses its inputs (association learned from historical data), not what causes a failure. Related inputs share credit. Units: points of the model score (0-1)."
}
```

- `contribution` is how many points of the **score** a feature added (positive, "raises the failure score") or removed (negative), starting from the model's average score `base_value`. All contributions plus `base_value` add up to the score.
- Features such as `temp_diff` and `power_w` are **engineered** from the raw inputs (`engineered_from` shows how); the model uses the temperature *gap*, not the absolute temperatures.
- This is an **association learned from historical data**, not a cause. Related inputs share credit. It is meant for sanity-checking alerts with engineers.
- The explanation code is separate from the prediction code: predictions never import `shap`.

## 8. Model versioning

```text
artifacts/production/
├── predictive_maintenance_model.joblib      the CURRENT fitted pipeline (+ a copy of its metadata)
├── model_metadata.json                      readable metadata + the SHA-256 of the .joblib file
├── model_registry.json                      every version, its date, checksum and status
└── versions/
    ├── v1.0.0/                          built with scikit-learn 1.9.1 (superseded)
    └── v1.0.1/                          built with scikit-learn 1.10.0 (current): an untouched copy of every version ever built
```

- Version numbers are `MAJOR.MINOR.PATCH`. **MAJOR**: the input or output format changes (callers must change). **MINOR**: the model is rebuilt with new data, settings or thresholds. **PATCH**: documentation, metadata or build fixes that do not change predictions.
- Every prediction carries `model_version`, so any result can be traced to the exact model.
- A version directory is **never overwritten**; building the same version again raises an error. Before a new version becomes current, the previous one is preserved under `versions/` and marked `superseded` in the registry.
- **Roll back:** use `load_model(version="<number>")` for an older model (it must have been built with your installed scikit-learn), or copy the two files from `versions/v<number>/` over the files in `artifacts/production/` and set `current_version` (and the statuses) in `model_registry.json`.
- **Example of a PATCH release:** 1.0.0 was built with scikit-learn 1.9.1 and could not be opened by 1.10.0. 1.0.1 is the same recipe (same settings, same training data) rebuilt with 1.10.0. Scoring all 8,000 training machine-runs with both versions gave **identical scores, alerts and risk categories**, so the change is a PATCH. Each entry in `model_registry.json` records the scikit-learn version and the reason for the build.
- `model_metadata.json` documents: hyperparameters, training-data fingerprint (rows, failures, SHA-256 of the training file), feature schema, thresholds and their validation results, risk bands, calibration table, validation metrics (nested cross-validation from Phase 5, out-of-fold, and training-set), library versions, limitations, and the written reason for the build. It holds no secrets and no machine-specific paths.
- **Evaluation status of version 1.0.1:** the tuned model has been validated on the training split only. A confirmation on the held-out test set has **not** been done yet (`evaluation_status` in the metadata).

## 9. How to retrain

**Do not retrain without a reason.** Legitimate reasons: new labelled data, evidence that the sensors or machines have changed (drift), a new input feature, or a better model from a new tuning round. "To see what happens" is not one.

Version 1.0.0 was built once from the Phase 5 selection, because the selected model had never been saved as a fitted pipeline; version 1.0.1 is the same recipe rebuilt for scikit-learn 1.10.0. Both used the settings in `artifacts/experiments/optimization/final_selection.json`: `{"n_estimators": 400, "min_samples_split": 2, "min_samples_leaf": 2, "max_features": 1.0, "max_depth": 6, "class_weight": null}`.

To build a new version (from the project root):

```bash
python src/ml/build_model.py --version 1.1.0 --reason "Rebuilt with the 2027 maintenance records added to the training data"
```

Options: `--train-csv` (a different training file with the same columns as `data/processed/train.csv`), `--selection-json` (a different selection file: hyperparameters and thresholds), `--output-dir`. The script refuses to run without `--reason`, refuses an existing version number, and verifies the saved artifact by reloading it and comparing predictions.

Before building, decide what changes:

1. **New data, same settings:** prepare the new training split the way Phase 2 did (clean, stratified split, no test rows), then build. The script recomputes the out-of-fold validation, the calibration table and the risk-band statistics.
2. **New hyperparameters or a new model type:** repeat the tuning of Phase 5 (nested cross-validation) and update `final_selection.json`. Only a Random Forest can be packaged by this script.
3. **Build in the environment you will deploy in:** the artifact records and requires that scikit-learn version (see section 2).
4. **Thresholds are inputs, not outputs of the build.** They come from `final_selection.json` and belong to the model they were derived from. After any change to the model or data, re-derive them on validation data (Phases 4-5) first. The script prints a warning if the out-of-fold false-alarm rate at the alert threshold exceeds the 0.5 % budget.
5. After building: run the tests, check the printed validation numbers, and confirm on **fresh** held-out data (never the data used for tuning or for choosing the thresholds). Then give the new version a clear changelog entry in your own records.

## 10. Tests

```bash
python -m pytest                    # everything: 150 tests (about 1.5 minutes)
python -m pytest -m "not slow"      # skip the test that builds two model versions (about 40 s)
                                    # if the packaged model was built with another scikit-learn version, the tests stop with ONE message telling you to rebuild it
```

They cover: valid input, missing input, invalid numbers, unexpected machine type and fields, feature order, output format and types, risk-band boundaries, model loading, tamper and corruption detection, scikit-learn version compatibility, the versioning rules, explanations, and reproducibility (identical outputs, no refitting at inference, rebuilding from the recipe reproduces the packaged model, and the production feature engineering equals the Phase 2 and Phase 5 code).

## 11. Limitations (also in the metadata)

- Trained on the synthetic **AI4I 2020** dataset: failures follow documented rules, which real machines will not.
- The score is **uncalibrated**; roughly 15 % of failures cannot be detected from these sensors; inputs outside the training range are extrapolations.
- Thresholds were derived from models trained on 6,400 rows and are applied to a model trained on 8,000 rows.
- Not yet confirmed on the held-out test set.
- The model only knows the six inputs above and the machine types L, M and H.
