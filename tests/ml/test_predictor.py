import json

import pandas as pd
import pytest

from ml import InputValidationError, classify_machine_risk, predict_failure, predict_failure_probability, risk_category, validate_input

RESULT_KEYS = {"predicted_class", "predicted_label", "failure_probability", "risk_category", "model_version",
               "objective", "alert_threshold", "warnings"}


# ---------------------------------------------------------------- output format
def test_prediction_has_all_documented_fields(model, healthy):
    result = predict_failure(healthy)
    assert RESULT_KEYS <= set(result)
    assert result["predicted_class"] in (0, 1)
    assert result["predicted_label"] in ("failure alert", "no alert")
    assert 0.0 <= result["failure_probability"] <= 1.0
    assert result["risk_category"] in {b["name"] for b in model.risk_bands}
    assert result["model_version"] == model.metadata["model_version"]
    assert isinstance(result["warnings"], list)


def test_output_types_are_plain_python_and_json_serialisable(failure):
    result = predict_failure(failure)
    assert type(result["predicted_class"]) is int and type(result["failure_probability"]) is float
    json.dumps(result)
    json.dumps(classify_machine_risk(failure))


def test_single_dict_returns_a_dict_and_lists_return_lists(healthy, failure):
    assert isinstance(predict_failure(healthy), dict)
    assert isinstance(predict_failure([healthy, failure]), list)
    assert isinstance(predict_failure(pd.DataFrame([healthy, failure])), list)
    assert isinstance(predict_failure_probability(healthy), float)
    assert isinstance(predict_failure_probability([healthy]), list)


# ---------------------------------------------------------------- behaviour
def test_ordinary_machine_gets_no_alert_and_low_risk(healthy):
    result = predict_failure(healthy)
    assert result["predicted_class"] == 0 and result["risk_category"] == "LOW"
    assert result["failure_probability"] < 0.05


def test_clear_power_failure_gets_an_alert_and_critical_risk(failure):
    result = predict_failure(failure)
    assert result["predicted_class"] == 1 and result["risk_category"] == "CRITICAL"
    assert result["failure_probability"] > 0.535


def test_worn_tool_alone_is_raised_but_below_the_alert_threshold(worn_tool):
    """A tool-wear failure is only visible as 'worn tool': a raised score but no alert (a known limitation)."""
    result = predict_failure(worn_tool)
    assert result["risk_category"] in ("MEDIUM", "HIGH")
    assert result["failure_probability"] > predict_failure_probability({**worn_tool, "Tool wear [min]": 20})


def test_class_follows_the_threshold(model, healthy, failure, worn_tool):
    for record in (healthy, failure, worn_tool):
        raw_score = model.pipeline.predict_proba(validate_input(record, model.schema).frame)[0, 1]
        assert predict_failure(record)["predicted_class"] == int(raw_score >= model.thresholds["A"])


def test_alert_corresponds_to_the_high_and_critical_bands(healthy, failure, worn_tool):
    for record in (healthy, failure, worn_tool):
        r = predict_failure(record)
        assert (r["predicted_class"] == 1) == (r["risk_category"] in ("HIGH", "CRITICAL"))


def test_other_objectives_use_their_own_thresholds(model, failure):
    for objective in "ABC":
        r = predict_failure(failure, objective=objective)
        assert r["objective"] == objective and r["alert_threshold"] == model.thresholds[objective]
    assert model.thresholds["A"] < model.thresholds["C"] < model.thresholds["B"]


def test_unknown_objective_is_rejected(healthy):
    with pytest.raises(ValueError, match="Unknown objective"):
        predict_failure(healthy, objective="Z")


def test_batch_results_equal_single_results(healthy, failure, worn_tool):
    records = [healthy, failure, worn_tool]
    batch = predict_failure(records)
    assert batch == [predict_failure(r) for r in records]
    assert predict_failure_probability(records) == [predict_failure_probability(r) for r in records]


def test_dataframe_and_list_inputs_agree(healthy, failure):
    assert predict_failure(pd.DataFrame([healthy, failure])) == predict_failure([healthy, failure])


def test_aliases_and_canonical_names_give_the_same_prediction(healthy):
    aliased = {"type": "M", "air_temperature_k": 298.1, "process_temperature_k": 308.6, "rotational_speed_rpm": 1551,
               "torque_nm": 42.8, "tool_wear_min": 0}
    assert predict_failure(aliased) == predict_failure(healthy)


def test_classify_machine_risk_output(model, failure):
    result = classify_machine_risk(failure)
    assert {"risk_category", "risk_description", "failure_probability", "model_version", "warnings"} <= set(result)
    assert result["risk_category"] == "CRITICAL" and "alert" in result["risk_description"].lower()


def test_warnings_are_returned_for_unusual_inputs(healthy):
    healthy["Torque [Nm]"] = 500.0
    result = predict_failure(healthy)
    assert result["warnings"] and "outside the range seen in training" in result["warnings"][0]


# ---------------------------------------------------------------- invalid input is never scored
@pytest.mark.parametrize("function", [predict_failure, predict_failure_probability, classify_machine_risk])
def test_invalid_input_raises_a_validation_error(function, healthy):
    healthy["Type"] = "X"
    with pytest.raises(InputValidationError, match="unexpected value"):
        function(healthy)


@pytest.mark.parametrize("function", [predict_failure, predict_failure_probability, classify_machine_risk])
def test_missing_input_raises_a_validation_error(function, healthy):
    del healthy["Tool wear [min]"]
    with pytest.raises(InputValidationError, match="missing required feature"):
        function(healthy)


# ---------------------------------------------------------------- risk bands
BANDS = [{"name": "LOW", "lower": 0.0, "upper": 0.05}, {"name": "MEDIUM", "lower": 0.05, "upper": 0.215},
         {"name": "HIGH", "lower": 0.215, "upper": 0.535}, {"name": "CRITICAL", "lower": 0.535, "upper": 1.0}]


@pytest.mark.parametrize("score,expected", [(0.0, "LOW"), (0.0499, "LOW"), (0.05, "MEDIUM"), (0.2149, "MEDIUM"), (0.215, "HIGH"),
                                            (0.5349, "HIGH"), (0.535, "CRITICAL"), (1.0, "CRITICAL")])
def test_risk_band_boundaries(score, expected):
    assert risk_category(score, BANDS) == expected


def test_saved_bands_cover_zero_to_one_without_gaps(model):
    bands = model.risk_bands
    assert bands[0]["lower"] == 0.0 and bands[-1]["upper"] == 1.0
    assert all(a["upper"] == b["lower"] for a, b in zip(bands, bands[1:]))
    assert bands[2]["lower"] == model.thresholds["A"] and bands[3]["lower"] == model.thresholds["B"]
