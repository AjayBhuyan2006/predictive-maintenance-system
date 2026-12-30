import sys
sys.path.insert(0, "src")

from ml import predict_failure

normal_machine = {
    "Type": "M",
    "Air temperature [K]": 298.1,
    "Process temperature [K]": 308.6,
    "Rotational speed [rpm]": 1551,
    "Torque [Nm]": 42.8,
    "Tool wear [min]": 0,
}

risky_machine = {
    "Type": "H",
    "Air temperature [K]": 304.0,
    "Process temperature [K]": 313.2,
    "Rotational speed [rpm]": 1271,
    "Torque [Nm]": 68.6,
    "Tool wear [min]": 161,
}

print(predict_failure(normal_machine))
print(predict_failure(risky_machine))