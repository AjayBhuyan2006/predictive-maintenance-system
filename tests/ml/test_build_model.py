"""Tests of the build script: versioning, justification and the rule 'never overwrite a previous version'. They build into a temporary folder."""

import json

import pytest

from ml import build_model, clear_model_cache, load_model
from ml.model_loader import METADATA_FILENAME, MODEL_FILENAME, sha256_of

REASON = "Test build in a temporary folder to check the versioning rules."


def test_a_written_reason_is_required(tmp_path):
    for reason in ("", "   ", "too short"):
        with pytest.raises(ValueError, match="justification"):
            build_model.build("1.0.0", reason, output_dir=tmp_path)
    assert not any(tmp_path.iterdir())


def test_version_must_look_like_semantic_versioning(tmp_path):
    with pytest.raises(ValueError, match="major.minor.patch"):
        build_model.build("v1", REASON, output_dir=tmp_path)


def test_only_the_selected_random_forest_can_be_packaged(tmp_path):
    selection = json.loads(build_model.SELECTION_JSON.read_text())
    selection["selected_model"] = "XGBoost"
    other = tmp_path / "selection.json"
    other.write_text(json.dumps(selection))
    with pytest.raises(ValueError, match="Random Forest"):
        build_model.build("1.0.0", REASON, selection_json=other, output_dir=tmp_path / "out")


@pytest.mark.slow
def test_new_versions_preserve_the_previous_one_and_never_overwrite(tmp_path):
    out = tmp_path / "production"
    build_model.build("1.0.0", REASON, output_dir=out)
    first_hash = sha256_of(out / "versions" / "v1.0.0" / MODEL_FILENAME)

    # the same version number can never be built again
    with pytest.raises(FileExistsError, match="never overwritten"):
        build_model.build("1.0.0", REASON, output_dir=out)
    assert sha256_of(out / "versions" / "v1.0.0" / MODEL_FILENAME) == first_hash

    # a new version becomes current, and the old one is preserved byte for byte
    build_model.build("1.1.0", "Second test build to verify that version 1.0.0 is archived untouched.", output_dir=out)
    assert sha256_of(out / "versions" / "v1.0.0" / MODEL_FILENAME) == first_hash
    assert json.loads((out / METADATA_FILENAME).read_text())["model_version"] == "1.1.0"
    registry = json.loads((out / "model_registry.json").read_text())
    assert registry["current_version"] == "1.1.0"
    assert {v["version"]: v["status"] for v in registry["versions"]} == {"1.0.0": "superseded", "1.1.0": "current"}

    # both versions load, and the old one can still be used for a rollback
    clear_model_cache()
    assert load_model(out).version == "1.1.0"
    assert load_model(out, version="1.0.0").version == "1.0.0"
    assert load_model(out).metadata["provenance"]["build_reason"].startswith("Second test build")
    clear_model_cache()
