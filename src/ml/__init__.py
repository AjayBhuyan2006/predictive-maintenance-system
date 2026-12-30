"""
ml: the production prediction engine of the Predictive Maintenance project.

    from ml import predict_failure
    predict_failure({"Type": "M", "Air temperature [K]": 298.1, "Process temperature [K]": 308.6,
                     "Rotational speed [rpm]": 1551, "Torque [Nm]": 42.8, "Tool wear [min]": 0})

See src/ml/README.md for the input/output format, versioning and retraining.
"""

from .explainability import explain_prediction
from .model_loader import (LoadedModel, ModelCompatibilityError, ModelIntegrityError, ModelNotFoundError,
                           clear_model_cache, load_model, model_info)
from .predictor import classify_machine_risk, predict_failure, predict_failure_probability, risk_category
from .validation import InputValidationError, validate_input

__all__ = ["predict_failure", "predict_failure_probability", "classify_machine_risk", "explain_prediction",
           "load_model", "model_info", "clear_model_cache", "validate_input", "risk_category", "LoadedModel",
           "InputValidationError", "ModelNotFoundError", "ModelIntegrityError", "ModelCompatibilityError"]
