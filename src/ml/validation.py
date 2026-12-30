"""
validation.py
-------------
Checks every input BEFORE it reaches the model, and turns it into a clean DataFrame whose columns are in the
exact order the model expects.

Accepted input: one machine-run as a dict, several as a list of dicts, or a pandas DataFrame.
Feature names may be the training names ("Torque [Nm]") or the snake_case aliases ("torque_nm").

Hard errors (InputValidationError, with one message per problem): missing or extra fields, missing values,
non-numeric or non-finite numbers, physically impossible values, unknown machine type.
Warnings (returned, never raised): a value is valid but outside the range seen during training, so the model
is extrapolating.
"""

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

# One entry per model input. plausible_* are physical SANITY limits (errors); training ranges (warnings) are
# added from the training data when the artifact is built.
FEATURE_DEFINITIONS = [
    {"name": "Type", "alias": "type", "kind": "category", "allowed_values": ["L", "M", "H"],
     "description": "Product quality variant: L (low), M (medium) or H (high)"},
    {"name": "Air temperature [K]", "alias": "air_temperature_k", "kind": "number", "unit": "K",
     "plausible_min": 250.0, "plausible_max": 350.0, "min_inclusive": True, "description": "Surrounding air temperature"},
    {"name": "Process temperature [K]", "alias": "process_temperature_k", "kind": "number", "unit": "K",
     "plausible_min": 250.0, "plausible_max": 400.0, "min_inclusive": True, "description": "Temperature of the machining process"},
    {"name": "Rotational speed [rpm]", "alias": "rotational_speed_rpm", "kind": "number", "unit": "rpm",
     "plausible_min": 0.0, "plausible_max": 20000.0, "min_inclusive": False, "description": "Rotational speed of the tool"},
    {"name": "Torque [Nm]", "alias": "torque_nm", "kind": "number", "unit": "Nm",
     "plausible_min": 0.0, "plausible_max": 1000.0, "min_inclusive": False, "description": "Torque applied by the machine"},
    {"name": "Tool wear [min]", "alias": "tool_wear_min", "kind": "number", "unit": "min",
     "plausible_min": 0.0, "plausible_max": 5000.0, "min_inclusive": True, "description": "Minutes the current tool has been in use"},
]

# Columns that exist in the raw dataset but must NEVER be model inputs (Phase 2).
REJECTED_COLUMNS = {
    "UDI": "row identifier, not a machine measurement",
    "Product ID": "row identifier, not a machine measurement",
    "Machine failure": "this is the target the model predicts",
    "TWF": "failure-mode flag: part of the target definition (data leakage)",
    "HDF": "failure-mode flag: part of the target definition (data leakage)",
    "PWF": "failure-mode flag: part of the target definition (data leakage)",
    "OSF": "failure-mode flag: part of the target definition (data leakage)",
    "RNF": "failure-mode flag: part of the target definition (data leakage)",
}


def default_schema():
    """The schema without training ranges (used when no model is loaded)."""
    return {"features": [dict(f) for f in FEATURE_DEFINITIONS], "rejected_columns": dict(REJECTED_COLUMNS)}


class InputValidationError(ValueError):
    """Raised when the input is not acceptable. `.errors` holds one readable message per problem."""

    def __init__(self, errors):
        self.errors = list(errors)
        shown = self.errors[:25]
        extra = f"\n  ... and {len(self.errors) - 25} more" if len(self.errors) > 25 else ""
        plural = "s" if len(self.errors) != 1 else ""
        super().__init__(f"Input validation failed ({len(self.errors)} problem{plural}):\n  - " + "\n  - ".join(shown) + extra)


@dataclass(frozen=True)
class ValidatedInput:
    frame: pd.DataFrame            # columns in model order, numbers as float64, Type as upper-case text
    warnings: list                 # one list of warning texts per row
    single: bool                   # True when the caller passed one dict (so results are returned unwrapped)


def _is_missing(value):
    if value is None or value is pd.NA or value is pd.NaT:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    if isinstance(value, np.floating) and np.isnan(value):
        return True
    return isinstance(value, str) and value.strip() == ""


def _to_records(input_data):
    if isinstance(input_data, dict):
        return [input_data], True
    if isinstance(input_data, pd.DataFrame):
        if input_data.columns.duplicated().any():
            dup = sorted(set(input_data.columns[input_data.columns.duplicated()]))
            raise InputValidationError([f"The DataFrame has duplicated column names: {dup}"])
        if len(input_data) == 0:
            raise InputValidationError(["The DataFrame has no rows."])
        return input_data.to_dict("records"), False
    if isinstance(input_data, (list, tuple)):
        if len(input_data) == 0:
            raise InputValidationError(["The input list is empty: provide at least one machine-run."])
        bad = [i for i, r in enumerate(input_data) if not isinstance(r, dict)]
        if bad:
            raise InputValidationError([f"Row {i}: each item must be a dict of feature values, got {type(input_data[i]).__name__}." for i in bad])
        return list(input_data), False
    raise InputValidationError([f"Input must be a dict, a list of dicts or a pandas DataFrame, got {type(input_data).__name__}."])


def _check_number(value, spec, row, errors):
    name = spec["name"]
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating)):
        errors.append(f"Row {row}: '{name}' must be a number, got {type(value).__name__} {value!r}.")
        return None
    number = float(value)
    if not math.isfinite(number):
        errors.append(f"Row {row}: '{name}' must be a finite number, got {value!r}.")
        return None
    low, high, inclusive = spec["plausible_min"], spec["plausible_max"], spec.get("min_inclusive", True)
    too_low = number < low if inclusive else number <= low
    if too_low or number > high:
        lower_text = f"at least {low:g}" if inclusive else f"greater than {low:g}"
        errors.append(f"Row {row}: '{name}' must be {lower_text} and at most {high:g} {spec.get('unit', '')} "
                      f"(physical sanity limits), got {number:g}.")
        return None
    return number


def validate_input(input_data, schema=None):
    """Validate `input_data` against `schema` (defaults to the built-in schema) and return a ValidatedInput."""
    schema = schema or default_schema()
    specs = {f["name"]: f for f in schema["features"]}
    order = [f["name"] for f in schema["features"]]
    aliases = {f["alias"]: f["name"] for f in schema["features"]}
    rejected = schema.get("rejected_columns", REJECTED_COLUMNS)

    records, single = _to_records(input_data)
    errors, rows, row_warnings = [], [], []

    for row, record in enumerate(records):
        # ---- field names: canonical or alias, no duplicates, nothing unexpected ----
        clean, unknown = {}, []
        for key, value in record.items():
            name = key if key in specs else aliases.get(str(key).strip().lower())
            if name is None:
                unknown.append(key)
            elif name in clean:
                errors.append(f"Row {row}: feature '{name}' was provided more than once (as '{key}' and under another name).")
            else:
                clean[name] = value
        for key in unknown:
            reason = rejected.get(key)
            hint = f" ({reason}; it must not be sent)" if reason else f" (expected only: {order})"
            errors.append(f"Row {row}: unexpected field '{key}'{hint}.")
        missing = [n for n in order if n not in clean]
        if missing:
            errors.append(f"Row {row}: missing required feature(s): {missing}.")

        # ---- values ----
        values, warns = {}, []
        for name in order:
            if name not in clean:
                continue
            spec, value = specs[name], clean[name]
            if _is_missing(value):
                errors.append(f"Row {row}: '{name}' is missing (None, NaN or empty); no default value is assumed.")
                continue
            if spec["kind"] == "category":
                if not isinstance(value, str):
                    errors.append(f"Row {row}: '{name}' must be text ({', '.join(spec['allowed_values'])}), got {type(value).__name__} {value!r}.")
                    continue
                cleaned = value.strip().upper()
                if cleaned not in spec["allowed_values"]:
                    errors.append(f"Row {row}: '{name}' has unexpected value {value!r}; allowed values are {spec['allowed_values']}.")
                    continue
                if cleaned != value:
                    warns.append(f"'{name}' was normalised from {value!r} to {cleaned!r}.")
                values[name] = cleaned
            else:
                number = _check_number(value, spec, row, errors)
                if number is None:
                    continue
                values[name] = number
                lo, hi = spec.get("training_min"), spec.get("training_max")
                if lo is not None and (number < lo or number > hi):
                    warns.append(f"'{name}' = {number:g} is outside the range seen in training ({lo:g} to {hi:g}); "
                                 f"the model is extrapolating, so treat the result with extra caution.")

        # ---- relationship between two inputs ----
        air, proc = values.get("Air temperature [K]"), values.get("Process temperature [K]")
        if air is not None and proc is not None:
            if proc <= air:
                errors.append(f"Row {row}: 'Process temperature [K]' ({proc:g}) must be higher than 'Air temperature [K]' ({air:g}).")
            else:
                lo, hi = schema.get("temp_gap_training_range", (None, None))
                if lo is not None and not (lo <= proc - air <= hi):
                    warns.append(f"The process-air temperature gap ({proc - air:.2f} K) is outside the range seen in training "
                                 f"({lo:.2f} to {hi:.2f} K); the gap is a key driver of the model, so treat the result with extra caution.")
        rows.append(values)
        row_warnings.append(warns)

    if errors:
        raise InputValidationError(errors)

    frame = pd.DataFrame(rows, columns=order)                       # enforces the model's column order
    for name in order:
        if specs[name]["kind"] == "number":
            frame[name] = frame[name].astype("float64")
    return ValidatedInput(frame=frame, warnings=row_warnings, single=single)
