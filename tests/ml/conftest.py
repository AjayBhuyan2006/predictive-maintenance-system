"""Shared fixtures. Sample records are real rows of the AI4I 2020 dataset, embedded here so tests do not need the raw data file."""

import copy

import pytest

from ml import ModelCompatibilityError, load_model

# UDI 1: an ordinary healthy machine-run.
HEALTHY = {"Type": "M", "Air temperature [K]": 298.1, "Process temperature [K]": 308.6,
           "Rotational speed [rpm]": 1551, "Torque [Nm]": 42.8, "Tool wear [min]": 0}
# UDI 5049: a power failure (power above the 9,000 W limit); clearly detectable.
FAILURE = {"Type": "H", "Air temperature [K]": 304.0, "Process temperature [K]": 313.2,
           "Rotational speed [rpm]": 1271, "Torque [Nm]": 68.6, "Tool wear [min]": 161}
# UDI 3866: a tool-wear failure; the model sees only a worn tool.
WORN_TOOL = {"Type": "H", "Air temperature [K]": 302.6, "Process temperature [K]": 311.5,
             "Rotational speed [rpm]": 1629, "Torque [Nm]": 34.4, "Tool wear [min]": 228}


@pytest.fixture(scope="session", autouse=True)
def _packaged_model_must_be_loadable():
    """Stop with ONE clear message if the packaged model was built with another scikit-learn version."""
    try:
        load_model()
    except ModelCompatibilityError as error:
        pytest.exit(f"\n\nThe packaged model cannot be used with the installed scikit-learn:\n{error}\n", returncode=2)


@pytest.fixture(scope="session")
def model():
    return load_model()


@pytest.fixture
def healthy():
    return copy.deepcopy(HEALTHY)


@pytest.fixture
def failure():
    return copy.deepcopy(FAILURE)


@pytest.fixture
def worn_tool():
    return copy.deepcopy(WORN_TOOL)
