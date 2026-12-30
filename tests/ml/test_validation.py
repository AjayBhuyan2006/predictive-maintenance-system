import math

import numpy as np
import pandas as pd
import pytest

from ml import InputValidationError, validate_input

FEATURES = ["Type", "Air temperature [K]", "Process temperature [K]", "Rotational speed [rpm]", "Torque [Nm]", "Tool wear [min]"]


def errors_of(record, schema=None):
    with pytest.raises(InputValidationError) as info:
        validate_input(record, schema)
    return info.value.errors


# ---------------------------------------------------------------- valid input
def test_valid_record_is_accepted(healthy):
    result = validate_input(healthy)
    assert result.single is True
    assert list(result.frame.columns) == FEATURES
    assert result.frame.iloc[0]["Torque [Nm]"] == 42.8
    assert result.warnings == [[]]


def test_numbers_become_float64_and_type_is_text(healthy):
    frame = validate_input(healthy).frame
    assert all(frame[c].dtype == "float64" for c in FEATURES[1:])
    assert frame.iloc[0]["Type"] == "M"


def test_snake_case_aliases_are_accepted(healthy):
    aliased = {"type": "M", "air_temperature_k": 298.1, "process_temperature_k": 308.6,
               "rotational_speed_rpm": 1551, "torque_nm": 42.8, "tool_wear_min": 0}
    assert validate_input(aliased).frame.equals(validate_input(healthy).frame)


def test_numpy_numbers_are_accepted(healthy):
    healthy["Torque [Nm]"] = np.float32(42.8)
    healthy["Rotational speed [rpm]"] = np.int64(1551)
    validate_input(healthy)


def test_type_is_normalised_with_a_warning(healthy):
    healthy["Type"] = " m "
    result = validate_input(healthy)
    assert result.frame.iloc[0]["Type"] == "M"
    assert "normalised" in result.warnings[0][0]


# ---------------------------------------------------------------- feature order
def test_feature_order_does_not_matter_for_dicts(healthy):
    shuffled = dict(reversed(list(healthy.items())))
    assert list(validate_input(shuffled).frame.columns) == FEATURES


def test_feature_order_is_fixed_for_dataframes(healthy):
    df = pd.DataFrame([healthy])[list(reversed(FEATURES))]
    assert list(validate_input(df).frame.columns) == FEATURES


# ---------------------------------------------------------------- missing input
def test_missing_feature_is_reported_by_name(healthy):
    del healthy["Torque [Nm]"]
    errors = errors_of(healthy)
    assert any("missing required feature" in e and "Torque [Nm]" in e for e in errors)


@pytest.mark.parametrize("empty", [None, float("nan"), np.nan, "", "   ", pd.NA])
def test_missing_values_are_rejected(healthy, empty):
    healthy["Tool wear [min]"] = empty
    assert any("'Tool wear [min]' is missing" in e for e in errors_of(healthy))


def test_missing_machine_type_value(healthy):
    healthy["Type"] = None
    assert any("'Type' is missing" in e for e in errors_of(healthy))


# ---------------------------------------------------------------- invalid numbers
@pytest.mark.parametrize("bad", ["hot", "42,8", "42.8", [1, 2], {"v": 1}])
def test_non_numeric_values_are_rejected(healthy, bad):
    healthy["Torque [Nm]"] = bad
    assert any("must be a number" in e for e in errors_of(healthy))


@pytest.mark.parametrize("bad", [True, False, np.bool_(True)])
def test_booleans_are_not_numbers(healthy, bad):
    healthy["Torque [Nm]"] = bad
    assert any("must be a number" in e for e in errors_of(healthy))


@pytest.mark.parametrize("bad", [math.inf, -math.inf])
def test_infinite_values_are_rejected(healthy, bad):
    healthy["Rotational speed [rpm]"] = bad
    assert any("finite" in e for e in errors_of(healthy))


@pytest.mark.parametrize("field,bad", [
    ("Torque [Nm]", -5), ("Torque [Nm]", 0), ("Rotational speed [rpm]", 0), ("Rotational speed [rpm]", -100),
    ("Tool wear [min]", -1), ("Air temperature [K]", 10), ("Air temperature [K]", 900), ("Process temperature [K]", 1000)])
def test_physically_impossible_values_are_rejected(healthy, field, bad):
    healthy[field] = bad
    errors = errors_of(healthy)
    assert any(field in e and "sanity limits" in e for e in errors)


def test_tool_wear_of_zero_is_valid(healthy):
    healthy["Tool wear [min]"] = 0
    validate_input(healthy)


def test_process_temperature_must_exceed_air_temperature(healthy):
    healthy["Process temperature [K]"] = 297.0
    assert any("must be higher than" in e for e in errors_of(healthy))


# ---------------------------------------------------------------- machine type
@pytest.mark.parametrize("bad", ["X", "Z", "LOW", "MM", "1"])
def test_unexpected_machine_type_is_rejected(healthy, bad):
    healthy["Type"] = bad
    errors = errors_of(healthy)
    assert any("unexpected value" in e and "['L', 'M', 'H']" in e for e in errors)


@pytest.mark.parametrize("bad", [1, 2.5, True, ["M"]])
def test_machine_type_must_be_text(healthy, bad):
    healthy["Type"] = bad
    assert any("must be text" in e for e in errors_of(healthy))


# ---------------------------------------------------------------- unexpected fields
@pytest.mark.parametrize("leak", ["TWF", "HDF", "PWF", "OSF", "RNF", "Machine failure"])
def test_failure_columns_are_refused_as_leakage(healthy, leak):
    healthy[leak] = 0
    assert any(leak in e and "must not be sent" in e for e in errors_of(healthy))


@pytest.mark.parametrize("identifier", ["UDI", "Product ID"])
def test_identifiers_are_refused(healthy, identifier):
    healthy[identifier] = 1
    assert any(identifier in e and "identifier" in e for e in errors_of(healthy))


def test_unknown_field_is_refused(healthy):
    healthy["colour"] = "red"
    assert any("unexpected field 'colour'" in e for e in errors_of(healthy))


def test_same_feature_given_twice_is_refused(healthy):
    healthy["torque_nm"] = 10.0
    assert any("more than once" in e for e in errors_of(healthy))


# ---------------------------------------------------------------- whole-input problems
def test_all_problems_are_reported_together():
    errors = errors_of({"Type": "X", "Air temperature [K]": "hot", "Process temperature [K]": None, "Torque [Nm]": -3, "TWF": 1})
    assert len(errors) >= 6


def test_error_message_is_readable(healthy):
    healthy["Type"] = "X"
    with pytest.raises(InputValidationError, match="Input validation failed \\(1 problem\\)"):
        validate_input(healthy)


@pytest.mark.parametrize("bad", [[], (), pd.DataFrame(columns=FEATURES), None, 42, "text", pd.Series([1, 2])])
def test_unusable_inputs_are_rejected(bad):
    with pytest.raises(InputValidationError):
        validate_input(bad)


def test_list_must_contain_dicts(healthy):
    assert any("Row 1" in e for e in errors_of([healthy, "oops"]))


def test_duplicate_dataframe_columns_are_rejected(healthy):
    df = pd.DataFrame([healthy])
    df = pd.concat([df, df[["Torque [Nm]"]]], axis=1)
    assert any("duplicated column" in e for e in errors_of(df))


def test_batch_reports_the_row_number(healthy):
    bad = dict(healthy, **{"Torque [Nm]": -1})
    errors = errors_of([healthy, bad, healthy])
    assert errors and all(e.startswith("Row 1:") for e in errors)


def test_batch_returns_one_frame_row_per_record(healthy, failure):
    result = validate_input(pd.DataFrame([healthy, failure]))
    assert result.single is False and len(result.frame) == 2 and len(result.warnings) == 2


# ---------------------------------------------------------------- warnings (valid but unusual)
def test_values_outside_the_training_range_give_a_warning_not_an_error(model, healthy):
    healthy["Torque [Nm]"] = 500.0
    result = validate_input(healthy, model.schema)
    assert any("outside the range seen in training" in w for w in result.warnings[0])


def test_unusual_temperature_gap_gives_a_warning(model, healthy):
    healthy["Process temperature [K]"] = healthy["Air temperature [K]"] + 25.0
    result = validate_input(healthy, model.schema)
    assert any("temperature gap" in w for w in result.warnings[0])


def test_typical_input_gives_no_warning(model, healthy):
    assert validate_input(healthy, model.schema).warnings == [[]]
