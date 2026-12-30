import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.pipeline import Pipeline

from ml import predict_failure, predict_failure_probability
from ml.preprocessing import RAW_FEATURES, FeatureEngineer, build_production_pipeline

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TRAIN_CSV = PROJECT_ROOT / "data" / "processed" / "train.csv"

needs_training_data = pytest.mark.skipif(not TRAIN_CSV.exists(), reason="training split not available")


@pytest.fixture(scope="module")
def training_data():
    data = pd.read_csv(TRAIN_CSV, index_col="source_row_index")
    return data[RAW_FEATURES], data["Machine failure"]


# ---------------------------------------------------------------- the same input always gives the same output
def test_repeated_predictions_are_identical(healthy, failure):
    assert predict_failure(failure) == predict_failure(failure)
    assert [predict_failure_probability(healthy) for _ in range(5)] == [predict_failure_probability(healthy)] * 5


def test_field_order_does_not_change_the_prediction(failure):
    shuffled = dict(reversed(list(failure.items())))
    assert predict_failure(shuffled) == predict_failure(failure)


def test_a_record_scores_the_same_alone_or_inside_a_batch(healthy, failure, worn_tool):
    alone = predict_failure_probability(failure)
    assert predict_failure_probability([healthy, failure, worn_tool])[1] == alone
    assert predict_failure_probability([failure, worn_tool, healthy])[0] == alone


# ---------------------------------------------------------------- nothing is re-fitted at prediction time
def test_prediction_never_refits_anything(monkeypatch, healthy):
    def forbidden(*args, **kwargs):
        raise AssertionError("fit was called during prediction")
    monkeypatch.setattr(Pipeline, "fit", forbidden)
    monkeypatch.setattr(Pipeline, "fit_transform", forbidden)
    monkeypatch.setattr(FeatureEngineer, "fit", forbidden)
    predict_failure(healthy)


def test_prediction_does_not_change_the_loaded_model(model, healthy, failure):
    forest = model.pipeline[-1]
    before = (id(forest), len(forest.estimators_), forest.feature_importances_.copy())
    predict_failure([healthy, failure])
    assert (id(forest), len(forest.estimators_)) == before[:2]
    assert np.array_equal(forest.feature_importances_, before[2])


# ---------------------------------------------------------------- the artifact equals its recipe (training is reproducible)
@needs_training_data
def test_rebuilding_from_the_recipe_reproduces_the_packaged_model(model, training_data):
    X, y = training_data
    rebuilt = build_production_pipeline(model.metadata["hyperparameters"]).fit(X, y)
    sample = X.sample(600, random_state=0)
    assert np.allclose(rebuilt.predict_proba(sample)[:, 1], model.pipeline.predict_proba(sample)[:, 1], atol=1e-12)


@needs_training_data
def test_training_twice_gives_identical_models(model, training_data):
    X, y = training_data
    params = model.metadata["hyperparameters"]
    # Single-threaded scoring: with several threads the forest adds its trees' votes in a varying order,
    # which can change the last decimal places (the trees themselves are always identical).
    first = build_production_pipeline(params).fit(X, y).set_params(model__n_jobs=1).predict_proba(X.head(300))[:, 1]
    second = build_production_pipeline(params).fit(X, y).set_params(model__n_jobs=1).predict_proba(X.head(300))[:, 1]
    assert np.array_equal(first, second)


# ---------------------------------------------------------------- identical to the preprocessing used in Phases 2-5
@needs_training_data
def test_feature_engineering_matches_the_phase_2_code(training_data):
    phase2 = pytest.importorskip("preprocessing.features")
    X, _ = training_data
    mine = FeatureEngineer().fit_transform(X)
    theirs = phase2.FeatureEngineer().fit_transform(X)
    assert list(mine.columns) == list(theirs.columns)
    pd.testing.assert_frame_equal(mine, theirs)


@needs_training_data
def test_processed_columns_match_the_phase_2_feature_list(model):
    import json
    listed = json.loads((PROJECT_ROOT / "data" / "processed" / "feature_list.json").read_text())["final_model_input_columns"]
    assert model.metadata["model_input_columns_after_preprocessing"] == listed


@needs_training_data
def test_packaged_model_matches_the_phase_5_pipeline_construction(model, training_data):
    optimization = pytest.importorskip("optimization.search_spaces")
    X, y = training_data
    phase5 = optimization.build_search_pipeline("Random Forest", params=model.metadata["hyperparameters"]).fit(X, y)
    sample = X.sample(400, random_state=1)
    assert np.allclose(phase5.predict_proba(sample)[:, 1], model.pipeline.predict_proba(sample)[:, 1], atol=1e-12)


@needs_training_data
def test_packaged_model_never_saw_the_test_split(model):
    assert model.metadata["training_data"]["file"] == "data/processed/train.csv"
    assert model.metadata["training_data"]["rows"] == 8000


# ---------------------------------------------------------------- prediction does not need SHAP
def test_predictions_work_without_importing_shap(failure):
    code = ("import sys, json; sys.path.insert(0, 'src'); import ml; "
            f"r = ml.predict_failure({failure!r}); print(r['risk_category'], 'shap' in sys.modules)")
    out = subprocess.run([sys.executable, "-c", code], cwd=PROJECT_ROOT, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert out.stdout.split() == ["CRITICAL", "False"]
