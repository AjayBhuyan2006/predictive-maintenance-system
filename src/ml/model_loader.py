"""
model_loader.py
---------------
Loads the packaged model from artifacts/production/ and checks that it is intact.

Files in the artifact directory:
    predictive_maintenance_model.joblib   the fitted pipeline + a copy of its metadata
    model_metadata.json                   human-readable metadata (+ the SHA-256 of the .joblib file)
    model_registry.json                   list of all versions
    versions/v<version>/                  an untouched copy of every version ever built

SECURITY NOTE: joblib files are Python pickles, and unpickling untrusted data can run arbitrary code.
Only load artifacts that you built yourself or received from a source you trust. This loader checks the
file's SHA-256 against the metadata BEFORE unpickling, which detects accidental corruption or tampering of
the .joblib file (but cannot protect against someone who replaces both files).
"""

import hashlib
import json
import warnings
from dataclasses import dataclass
from pathlib import Path

import joblib

from . import preprocessing as _preprocessing  # noqa: F401  (the pickle refers to classes defined there)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_DIR = PROJECT_ROOT / "artifacts" / "production"
MODEL_FILENAME = "predictive_maintenance_model.joblib"
METADATA_FILENAME = "model_metadata.json"
REGISTRY_FILENAME = "model_registry.json"


class ModelNotFoundError(FileNotFoundError):
    """The model artifact or its metadata does not exist."""


class ModelIntegrityError(RuntimeError):
    """The model artifact does not match its metadata (corrupted, incomplete or modified)."""


class ModelCompatibilityError(RuntimeError):
    """The model was built with a different scikit-learn version than the one installed, so it cannot be loaded safely."""


@dataclass
class LoadedModel:
    pipeline: object          # fitted scikit-learn Pipeline (feature engineering -> encoding -> Random Forest)
    metadata: dict
    path: Path
    sha256: str

    @property
    def version(self):
        return self.metadata["model_version"]

    @property
    def schema(self):
        return self.metadata["feature_schema"]

    @property
    def risk_bands(self):
        return self.metadata["risk_bands"]

    @property
    def thresholds(self):
        return {key: spec["threshold"] for key, spec in self.metadata["operating_thresholds"]["objectives"].items()}

    @property
    def default_objective(self):
        return self.metadata["operating_thresholds"]["default_objective"]


_CACHE = {}


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _artifact_dir(model_dir, version):
    base = Path(model_dir) if model_dir else DEFAULT_MODEL_DIR
    return base / "versions" / f"v{version}" if version else base


def _minor(version_text):
    return tuple(str(version_text).split(".")[:2])


def _compatibility_message(built_with, installed, file_name):
    return (f"{file_name} was built with scikit-learn {built_with}, but scikit-learn {installed} is installed. "
            "A saved scikit-learn model can only be loaded safely by the scikit-learn version that built it, because the internal "
            "structure of the trees changes between versions (loading may crash, or silently give different predictions). "
            f"Fix: either install the matching version (pip install scikit-learn=={built_with}) or rebuild the model on this computer: "
            'python src/ml/build_model.py --version <a NEW version number> --reason "Rebuilt for scikit-learn ' + installed + '". '
            "The existing versions are preserved.")


def load_model(model_dir=None, version=None, verify_checksum=True, use_cache=True, allow_version_mismatch=False):
    """
    Load the current model (or a specific archived `version`, e.g. "1.0.0").

    The result is cached, so calling this on every prediction is cheap.
    Raises ModelNotFoundError if files are missing, ModelIntegrityError if they do not match their metadata,
    and ModelCompatibilityError if the model was built with a different scikit-learn version than the installed one.
    `allow_version_mismatch=True` tries to load such a model anyway (at your own risk; predictions may differ).
    """
    import sklearn

    directory = _artifact_dir(model_dir, version).resolve()
    key = (str(directory), verify_checksum, allow_version_mismatch)
    if use_cache and key in _CACHE:
        return _CACHE[key]

    model_file, metadata_file = directory / MODEL_FILENAME, directory / METADATA_FILENAME
    for f in (model_file, metadata_file):
        if not f.exists():
            raise ModelNotFoundError(f"Required file not found: {f}. Build the model with:  python src/ml/build_model.py --version 1.0.0 --reason \"...\"")

    with open(metadata_file, encoding="utf-8") as f:
        metadata_json = json.load(f)
    expected = metadata_json.get("artifact", {}).get("sha256")
    actual = sha256_of(model_file)
    if verify_checksum and expected != actual:
        raise ModelIntegrityError(f"Checksum mismatch for {model_file.name}: metadata says {expected}, file is {actual}. "
                                  "The file is corrupted or was modified; do not use it.")

    built_with = metadata_json.get("library_versions", {}).get("scikit-learn")
    mismatch = bool(built_with) and _minor(built_with) != _minor(sklearn.__version__)
    if mismatch and not allow_version_mismatch:
        raise ModelCompatibilityError(_compatibility_message(built_with, sklearn.__version__, model_file.name))
    try:
        bundle = joblib.load(model_file)
    except Exception as error:
        if mismatch:
            raise ModelCompatibilityError(_compatibility_message(built_with, sklearn.__version__, model_file.name)) from error
        raise ModelIntegrityError(f"{model_file.name} could not be read ({type(error).__name__}: {error}).") from error
    if not isinstance(bundle, dict) or "pipeline" not in bundle or "metadata" not in bundle:
        raise ModelIntegrityError(f"{model_file.name} does not have the expected structure (pipeline + metadata).")
    embedded = bundle["metadata"]
    stored = {k: v for k, v in metadata_json.items() if k != "artifact"}
    if embedded != stored:
        raise ModelIntegrityError("The metadata embedded in the model file differs from model_metadata.json "
                                  f"(versions: {embedded.get('model_version')!r} vs {stored.get('model_version')!r}).")

    if mismatch:
        warnings.warn(f"Loading a model built with scikit-learn {built_with} under {sklearn.__version__} (allow_version_mismatch=True). "
                      "Predictions may be wrong; rebuild the model for this environment.", UserWarning)
    pipeline = bundle["pipeline"]
    pipeline.set_params(model__n_jobs=1)          # single-machine requests are faster without a thread pool; results are identical

    loaded = LoadedModel(pipeline=pipeline, metadata=embedded, path=model_file, sha256=actual)
    if use_cache:
        _CACHE[key] = loaded
    return loaded


def clear_model_cache():
    _CACHE.clear()


def model_info(model_dir=None, version=None):
    """A short summary of the model: version, thresholds, risk bands, metrics and limitations."""
    model = load_model(model_dir, version)
    m = model.metadata
    return {"model_version": m["model_version"], "algorithm": m["algorithm"], "created_at_utc": m["created_at_utc"],
            "default_objective": model.default_objective, "thresholds": model.thresholds,
            "risk_bands": [{k: b[k] for k in ("name", "lower", "upper")} for b in model.risk_bands],
            "validation_metrics": m["metrics"]["validation_nested_cv"], "limitations": m["limitations"]}
