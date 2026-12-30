"""
model_comparison.py
-------------------
Turns per-fold cross-validation scores into comparison tables and saves the
experiment in a structured, re-loadable format (CSV + JSON).
"""

import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .train import METRIC_COLUMNS

# artifacts/experiments/ at the project root
EXPERIMENTS_DIR = Path(__file__).resolve().parents[2] / "artifacts" / "experiments"


def summarise_folds(fold_df, group_cols=("model",)):
    """
    Average the per-fold scores of each model and keep the spread (std).
    The std shows how much a score moves from fold to fold: differences
    smaller than the std should not be treated as real.
    """
    group_cols = list(group_cols)
    value_cols = METRIC_COLUMNS + ["fit_time_s", "train_pr_auc", "train_recall"]
    mean = fold_df.groupby(group_cols, sort=False)[value_cols].mean()
    std = fold_df.groupby(group_cols, sort=False)[METRIC_COLUMNS].std()
    std.columns = [f"{c}_std" for c in std.columns]
    summary = mean.join(std)
    summary["overfit_gap_pr_auc"] = summary["train_pr_auc"] - summary["pr_auc"]
    return summary.reset_index()


def file_md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def save_experiment(output_dir, tables, metadata):
    """
    Save every result table as CSV and the run description as JSON.

    tables   : {filename_without_extension: DataFrame}
    metadata : dict (configuration, versions, data fingerprint, ...)
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(output_dir / f"{name}.csv", index=False)

    metadata = dict(metadata)
    metadata["saved_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    metadata["python"] = platform.python_version()
    with open(output_dir / "experiment_metadata.json", "w") as f:
        json.dump(metadata, f, indent=2, default=str)
    return sorted(p.name for p in output_dir.iterdir())
