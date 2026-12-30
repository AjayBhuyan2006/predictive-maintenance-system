import json
import re
import shutil

import pytest

import sklearn

from ml import (ModelCompatibilityError, ModelIntegrityError, ModelNotFoundError, clear_model_cache, load_model, model_info,
                predict_failure)
from ml.model_loader import DEFAULT_MODEL_DIR, METADATA_FILENAME, MODEL_FILENAME, sha256_of


@pytest.fixture
def copy_of_artifacts(tmp_path):
    """A throw-away copy of the production folder, so tests can damage it safely."""
    target = tmp_path / "production"
    shutil.copytree(DEFAULT_MODEL_DIR, target)
    clear_model_cache()
    yield target
    clear_model_cache()


def test_model_loads_and_is_a_fitted_pipeline(model):
    assert [name for name, _ in model.pipeline.steps] == ["engineer", "columns", "model"]
    assert hasattr(model.pipeline[-1], "estimators_")                     # the forest is fitted
    assert model.pipeline[-1].n_features_in_ == 12


def test_loaded_model_exposes_version_thresholds_and_schema(model):
    assert re.fullmatch(r"\d+\.\d+\.\d+", model.version)
    assert set(model.thresholds) == {"A", "B", "C"} and model.default_objective == "A"
    assert model.schema["feature_order"] == ["Type", "Air temperature [K]", "Process temperature [K]",
                                             "Rotational speed [rpm]", "Torque [Nm]", "Tool wear [min]"]
    assert all(0 < t < 1 for t in model.thresholds.values())


def test_metadata_contains_everything_the_task_requires(model):
    m = model.metadata
    for key in ["model_version", "created_at_utc", "algorithm", "hyperparameters", "training_data", "feature_schema",
                "operating_thresholds", "risk_bands", "calibration", "metrics", "evaluation_status", "limitations", "library_versions"]:
        assert key in m, key
    assert m["metrics"]["validation_nested_cv"]["held_out_pr_auc"] > 0.9
    assert m["calibration"]["calibrated"] is False
    assert m["evaluation_status"]["held_out_test_set_evaluated_for_this_model"] is False
    assert {"python", "scikit-learn", "numpy", "pandas"} <= set(m["library_versions"])


def test_metadata_file_matches_the_embedded_metadata_and_checksum():
    on_disk = json.loads((DEFAULT_MODEL_DIR / METADATA_FILENAME).read_text())
    assert on_disk["artifact"]["sha256"] == sha256_of(DEFAULT_MODEL_DIR / MODEL_FILENAME)
    assert on_disk["artifact"]["file"] == MODEL_FILENAME


def test_metadata_holds_no_secrets_or_machine_specific_paths():
    text = (DEFAULT_MODEL_DIR / METADATA_FILENAME).read_text().lower()
    assert not re.search(r"[a-z]:\\\\|/home/|/users/|/root/", text), "absolute path found"
    for word in ("password", "secret", "token", "api_key", "apikey", "credential"):
        assert word not in text


def test_loading_twice_returns_the_cached_object(model):
    assert load_model() is model


def test_forest_is_set_to_single_thread_for_inference(model):
    assert model.pipeline[-1].n_jobs == 1


def test_archived_version_loads_and_matches_the_current_model(model, healthy):
    archived = load_model(version=model.version)
    assert archived.path != model.path
    assert predict_failure(healthy, model=archived) == predict_failure(healthy, model=model)


def test_registry_lists_the_current_version(model):
    registry = json.loads((DEFAULT_MODEL_DIR / "model_registry.json").read_text())
    assert registry["current_version"] == model.version
    assert [v for v in registry["versions"] if v["status"] == "current"][0]["version"] == model.version
    assert (DEFAULT_MODEL_DIR / registry["versions"][-1]["path"] / MODEL_FILENAME).exists()


def test_model_info_summary(model):
    info = model_info()
    assert info["model_version"] == model.version and info["thresholds"] == model.thresholds and info["limitations"]


# ---------------------------------------------------------------- failure modes
def test_missing_artifact_gives_a_helpful_error(tmp_path):
    with pytest.raises(ModelNotFoundError, match="build_model"):
        load_model(tmp_path, use_cache=False)


def test_unknown_version_is_not_found():
    with pytest.raises(ModelNotFoundError):
        load_model(version="9.9.9", use_cache=False)


def test_modified_model_file_is_detected(copy_of_artifacts):
    file = copy_of_artifacts / MODEL_FILENAME
    data = bytearray(file.read_bytes())
    data[len(data) // 2] ^= 0xFF
    file.write_bytes(bytes(data))
    with pytest.raises(ModelIntegrityError, match="Checksum mismatch"):
        load_model(copy_of_artifacts, use_cache=False)


def test_truncated_model_file_is_detected(copy_of_artifacts):
    file = copy_of_artifacts / MODEL_FILENAME
    file.write_bytes(file.read_bytes()[:1000])
    with pytest.raises(ModelIntegrityError):
        load_model(copy_of_artifacts, use_cache=False)


def test_metadata_that_disagrees_with_the_model_is_detected(copy_of_artifacts):
    path = copy_of_artifacts / METADATA_FILENAME
    meta = json.loads(path.read_text())
    meta["model_version"] = "9.9.9"
    path.write_text(json.dumps(meta))
    with pytest.raises(ModelIntegrityError, match="differs"):
        load_model(copy_of_artifacts, use_cache=False)


# ---------------------------------------------------------------- scikit-learn version compatibility
def test_model_is_refused_when_scikit_learn_differs(monkeypatch, copy_of_artifacts):
    monkeypatch.setattr(sklearn, "__version__", "0.99.0")
    with pytest.raises(ModelCompatibilityError) as info:
        load_model(copy_of_artifacts, use_cache=False)
    message = str(info.value)
    assert "0.99.0" in message and "build_model.py" in message and "pip install scikit-learn==" in message


def test_version_mismatch_can_be_allowed_explicitly_with_a_warning(monkeypatch, copy_of_artifacts):
    monkeypatch.setattr(sklearn, "__version__", "0.99.0")
    with pytest.warns(UserWarning, match="allow_version_mismatch"):
        loaded = load_model(copy_of_artifacts, use_cache=False, allow_version_mismatch=True)
    assert loaded.version


def test_a_file_that_cannot_be_unpickled_gives_a_clear_error(monkeypatch, copy_of_artifacts):
    def broken(*args, **kwargs):
        raise TypeError("__cinit__() takes exactly 4 positional arguments (3 given)")
    from ml import model_loader
    monkeypatch.setattr(model_loader.joblib, "load", broken)
    with pytest.raises(ModelIntegrityError, match="could not be read"):
        load_model(copy_of_artifacts, use_cache=False)
    monkeypatch.setattr(sklearn, "__version__", "0.99.0")
    with pytest.raises(ModelCompatibilityError):
        load_model(copy_of_artifacts, use_cache=False, allow_version_mismatch=True)


def test_every_registered_version_is_preserved_and_documented():
    registry = json.loads((DEFAULT_MODEL_DIR / "model_registry.json").read_text())
    for entry in registry["versions"]:
        folder = DEFAULT_MODEL_DIR / entry["path"]
        assert (folder / MODEL_FILENAME).exists() and (folder / METADATA_FILENAME).exists()
        assert sha256_of(folder / MODEL_FILENAME) == entry["artifact_sha256"]
        assert entry["scikit_learn"]
