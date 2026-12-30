import pytest

shap = pytest.importorskip("shap")

from ml import InputValidationError, explain_prediction, predict_failure  # noqa: E402


def test_explanation_structure(failure):
    result = explain_prediction(failure, top_n=4)
    assert {"failure_probability", "base_value", "top_features", "other_features_total", "model_version", "note"} <= set(result)
    assert len(result["top_features"]) == 4
    assert {"feature", "value", "contribution", "direction"} <= set(result["top_features"][0])
    assert "not what causes" in result["note"]


def test_top_features_are_sorted_by_influence(failure):
    sizes = [abs(f["contribution"]) for f in explain_prediction(failure, top_n=6)["top_features"]]
    assert sizes == sorted(sizes, reverse=True)


def test_contributions_add_up_to_the_score(model, failure):
    result = explain_prediction(failure, top_n=3)
    total = result["base_value"] + sum(f["contribution"] for f in result["top_features"]) + result["other_features_total"]
    assert total == pytest.approx(result["failure_probability"], abs=2e-3)


def test_power_failure_is_explained_by_power(failure):
    top = explain_prediction(failure, top_n=3)["top_features"]
    power = [f for f in top if f["feature"] == "power_w"]
    assert power and power[0]["direction"] == "raises the failure score" and power[0]["contribution"] > 0.3
    assert power[0]["engineered_from"].startswith("Torque")
    assert power[0]["value"] > 9000                      # above the 9,000 W limit


def test_worn_tool_record_is_explained_by_tool_wear(worn_tool):
    top = explain_prediction(worn_tool, top_n=2)["top_features"]
    assert top[0]["feature"] in ("Tool wear [min]", "strain") and top[0]["contribution"] > 0


def test_ordinary_machine_has_only_small_contributions(healthy):
    result = explain_prediction(healthy)
    assert all(abs(f["contribution"]) < 0.05 for f in result["top_features"])


def test_batch_explanations(healthy, failure):
    results = explain_prediction([healthy, failure], top_n=2)
    assert isinstance(results, list) and len(results) == 2
    assert results[1]["failure_probability"] > results[0]["failure_probability"]


def test_explaining_does_not_change_predictions(failure):
    before = predict_failure(failure)
    explain_prediction(failure)
    assert predict_failure(failure) == before


def test_probability_in_the_explanation_matches_the_prediction(failure):
    assert explain_prediction(failure)["failure_probability"] == predict_failure(failure)["failure_probability"]


def test_explanations_validate_their_input(healthy):
    healthy["Type"] = "X"
    with pytest.raises(InputValidationError):
        explain_prediction(healthy)


@pytest.mark.parametrize("bad", [0, -1, 2.5, "3", None])
def test_top_n_must_be_a_positive_integer(failure, bad):
    with pytest.raises(ValueError, match="top_n"):
        explain_prediction(failure, top_n=bad)
