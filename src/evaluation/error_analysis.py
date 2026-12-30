"""
error_analysis.py
-----------------
Tools to understand WHAT KIND of records a model gets wrong.

Important: the failure-mode columns (TWF, HDF, PWF, OSF, RNF), the identifiers
(UDI, Product ID) and the "rule zones" below are used ONLY to describe mistakes
after the fact. They are never model inputs.

The rule zones come from the dataset's documentation and were verified in
Phase 1 to reproduce the HDF / PWF / OSF labels exactly:
    HDF zone: (process temp - air temp) < 8.6 K  AND  speed < 1380 rpm
    PWF zone: power < 3500 W  OR  power > 9000 W      (power = torque * rpm * 2*pi/60)
    OSF zone: tool wear * torque > 11000 (L) / 12000 (M) / 13000 (H) min*Nm
    TWF danger zone: tool wear >= 200 min (failure happens at a RANDOM point between 200 and 240)
"""

import numpy as np
import pandas as pd

from preprocessing.config import FAILURE_MODE_COLS, SENSOR_COLS

HDF_TEMP_DIFF, HDF_RPM = 8.6, 1380
PWF_LOW, PWF_HIGH = 3500, 9000
OSF_LIMITS = {"L": 11000, "M": 12000, "H": 13000}
TWF_WEAR_MIN = 200
NEAR = 0.10          # "near a boundary" = within 10 % of the limit


def build_analysis_frame(X, y, scores, threshold, raw_df):
    """One row per training record with prediction outcome, rule zones and failure modes."""
    f = X.copy()
    f["y_true"] = y.values
    f["score"] = scores
    f["pred"] = (scores >= threshold).astype(int)
    f["outcome"] = np.select(
        [(f.y_true == 1) & (f.pred == 1), (f.y_true == 0) & (f.pred == 1),
         (f.y_true == 1) & (f.pred == 0)], ["TP", "FP", "FN"], default="TN")

    # reference-only columns (NOT model inputs)
    f.insert(0, "UDI", raw_df.loc[X.index, "UDI"].values)
    f.insert(1, "Product ID", raw_df.loc[X.index, "Product ID"].values)
    for mode in FAILURE_MODE_COLS:
        f[mode] = raw_df.loc[X.index, mode].values

    rpm, torque, wear = f["Rotational speed [rpm]"], f["Torque [Nm]"], f["Tool wear [min]"]
    f["temp_diff"] = f["Process temperature [K]"] - f["Air temperature [K]"]
    f["power_w"] = torque * rpm * 2 * np.pi / 60
    f["strain"] = wear * torque
    f["osf_limit"] = f["Type"].map(OSF_LIMITS)

    f["hdf_zone"] = (f.temp_diff < HDF_TEMP_DIFF) & (rpm < HDF_RPM)
    f["pwf_zone"] = (f.power_w < PWF_LOW) | (f.power_w > PWF_HIGH)
    f["osf_zone"] = f.strain > f.osf_limit
    f["twf_danger"] = wear >= TWF_WEAR_MIN
    f["any_rule_zone"] = f.hdf_zone | f.pwf_zone | f.osf_zone

    # "near a boundary" but OUTSIDE the zone (a classic source of false alarms)
    f["near_hdf"] = (~f.hdf_zone) & (f.temp_diff < HDF_TEMP_DIFF * (1 + NEAR)) & (rpm < HDF_RPM * (1 + NEAR))
    f["near_pwf"] = (~f.pwf_zone) & (((f.power_w >= PWF_LOW) & (f.power_w < PWF_LOW * (1 + NEAR))) |
                                     ((f.power_w <= PWF_HIGH) & (f.power_w > PWF_HIGH * (1 - NEAR))))
    f["near_osf"] = (~f.osf_zone) & (f.strain > f.osf_limit * (1 - NEAR))
    f["near_any"] = f.near_hdf | f.near_pwf | f.near_osf

    f["wear_group"] = pd.cut(wear, [-1, 99, 199, 300], labels=["0-99 min", "100-199 min", ">=200 min"])
    return f


def segment_table(frame, by):
    """Per-segment counts and error rates."""
    g = frame.groupby(by, observed=True)
    out = pd.DataFrame({
        "records": g.size(),
        "real_failures": g["y_true"].sum(),
        "alerts": g["pred"].sum(),
        "TP": g["outcome"].apply(lambda s: (s == "TP").sum()),
        "FP": g["outcome"].apply(lambda s: (s == "FP").sum()),
        "FN": g["outcome"].apply(lambda s: (s == "FN").sum()),
    })
    out["recall"] = out["TP"] / out["real_failures"].replace(0, np.nan)
    out["precision"] = out["TP"] / out["alerts"].replace(0, np.nan)
    healthy = out["records"] - out["real_failures"]
    out["false_alarm_rate"] = out["FP"] / healthy.replace(0, np.nan)
    return out


def failure_mode_label(row):
    """Readable label of which failure mode(s) a real failure had (analysis only)."""
    modes = [m for m in FAILURE_MODE_COLS if row[m] == 1]
    return "+".join(modes) if modes else "none flagged"


def explain_record(row):
    """A plain-language, rule-based hypothesis for why a record was misclassified."""
    wear, td, rpm = row["Tool wear [min]"], row["temp_diff"], row["Rotational speed [rpm]"]
    if row["outcome"] == "FN":
        modes = failure_mode_label(row)
        if modes == "RNF":
            return "Random failure (RNF): happens by chance, no sensor signature to find."
        if modes == "TWF":
            return (f"Tool-wear failure at {wear:.0f} min: sensors only say 'worn tool'; "
                    "which worn tool fails is random (200-240 min).")
        if modes == "none flagged":
            return "Labelled as failure but no failure mode and no rule zone: sensors look ordinary (label noise?)."
        if row["any_rule_zone"]:
            return (f"Inside a rule zone ({modes}) but scored low ({row['score']:.2f}); "
                    "likely close to a boundary the model has not learned sharply.")
        return f"Failure ({modes}) outside the documented rule zones; score {row['score']:.2f}."
    if row["outcome"] == "FP":
        if row["twf_danger"]:
            return (f"Tool worn to {wear:.0f} min (danger zone) but did not fail: "
                    "tool-wear failures are random, so worn tools raise alarms.")
        if row["near_any"]:
            near = [n for n, flag in [("heat", row["near_hdf"]), ("power", row["near_pwf"]),
                                      ("strain", row["near_osf"])] if flag]
            return f"Just outside a failure zone ({', '.join(near)} boundary): a borderline operating point."
        return f"No obvious cause; borderline score {row['score']:.2f}."
    return ""
